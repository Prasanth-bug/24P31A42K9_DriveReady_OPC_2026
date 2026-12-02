# Install dependencies if needed: pip install -qU langchain langchain-groq langgraph chromadb gspread python-dotenv

# ===============================================================================
# DAY 5: MEMORY AND RAG (DIYA CREATIONS CROCHET SHOP ASSISTANT)
#
# This module combines:
# 1. Environment Setup & Groq LLM initialization
# 2. Google Sheets Lead Logging setup (from Day 4)
# 3. Diya Creations Crochet Catalog & Pydantic Data Model
# 4. ChromaDB Vector Knowledge Base storing 16 Shop Policies (RAG)
# 5. Agent Tools (Details, Pricing, Enquiry Logging, and Policy Retrieval)
# 6. LangGraph Agent with Checkpointer (InMemorySaver) for multi-tenant memory
# 7. Multi-Customer Conversation Testing with thread_id session isolation
# 8. Automated Evaluation Test Suite asserting policy answers and safety fallbacks
# ===============================================================================

import os
import json
from typing import Literal, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langchain_groq import ChatGroq
from langchain.tools import tool
import chromadb
from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents import create_agent

load_dotenv()

# ===============================================================================
# 1. SETUP & AUTHENTICATION
# ===============================================================================

try:
    from google.colab import userdata, auth
    api_key = userdata.get("agent1") or userdata.get("GROQ_API_KEY")
    IN_COLAB = True
except ImportError:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1")
    IN_COLAB = False

if not api_key:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' or 'agent1'.")

os.environ["GROQ_API_KEY"] = api_key

MODEL = "openai/gpt-oss-20b"

llm = ChatGroq(
    model=MODEL,
    temperature=0.2,
    max_retries=3
)

# Google Sheets authentication for persisting customer enquiries (optional locally)
ws = None
try:
    import gspread
    from google.auth import default

    if IN_COLAB:
        auth.authenticate_user()

    creds, _ = default()
    gc = gspread.authorize(creds)

    try:
        sh = gc.open("Diya Creations Enquiries")
    except gspread.SpreadsheetNotFound:
        sh = gc.create("Diya Creations Enquiries")

    ws = sh.sheet1
    if not ws.row_values(1):
        ws.append_row([
            "name",
            "item",
            "qty",
            "color",
            "date",
            "notes",
            "total"
        ])
    print("Google Sheet ready:", sh.url)
except Exception as sheet_err:
    print("Google Sheets not connected (running in local preview mode):", sheet_err)


# ==============================================================================
# 2. DIYA CREATIONS CATALOG & PYDANTIC SCHEMA
# ==============================================================================

CATALOG = {
    "strawberry keychain": {
        "price": 150,
        "category": "Keychain",
        "colors": ["Red", "Pink", "Pastel Pink"],
        "customizable": True
    },
    "watermelon keychain": {
        "price": 150,
        "category": "Keychain",
        "colors": ["Red & Green", "Pastel"],
        "customizable": True
    },
    "mini crochet charm": {
        "price": 120,
        "category": "Charm / Mini Plushie",
        "colors": ["Pastel", "Yellow", "Lavender", "Custom"],
        "customizable": True
    },
    "floral hair accessory": {
        "price": 180,
        "category": "Hair Accessory",
        "colors": ["Pink", "White", "Sunflower Yellow", "Custom"],
        "customizable": True
    }
}


class CrochetOrderEnquiry(BaseModel):
    """Customer crochet order enquiry data contract for Diya Creations."""

    name: str = Field(description="Customer's first name")
    item: Literal[
        "strawberry keychain",
        "watermelon keychain",
        "mini crochet charm",
        "floral hair accessory"
    ] = Field(description="Selected crochet item from the Diya Creations catalog")
    qty: int = Field(ge=1, description="Number of items requested")
    color: Optional[str] = Field(default="default", description="Requested yarn color or 'default'")
    date: str = Field(description="Needed-by or pickup/delivery date")
    notes: Optional[str] = Field(default="", description="Customization notes (pearl ends, gift wrap, stall pickup)")


# ==============================================================================
# 3. KNOWLEDGE BASE & CHROMADB VECTOR STORE (RAG)
# ==============================================================================

SHOP_FAQS = {
    "custom_colors": "Customers can request custom yarn colors such as pastel, lavender, pink, yellow, or red depending on yarn stock.",
    "making_time": "Handmade crochet items typically require 2 to 4 days of making time before dispatch or pickup, depending on quantity.",
    "bulk_orders": "Bulk and return-gift orders (5 or more items) are accepted and require advance notice so the owner can confirm making capacity.",
    "stall_pickup": "Customers can pick up their orders directly from the Diya Creations college/pop-up stall on their confirmed date.",
    "delivery": "Local delivery is available for Rs 40, and orders above Rs 800 qualify for free local delivery.",
    "gift_wrap": "Complimentary simple gift wrapping or thank-you tags can be added if requested in the order notes.",
    "custom_notes": "Small customizations like pearl ends on floral hair accessories or keyring clasps can be added in the notes field.",
    "yarn_material": "All Diya Creations crochet items are handmade using soft, skin-friendly cotton and milk-cotton yarn.",
    "washing_care": "Handmade crochet items should be gently hand-washed in cold water and air-dried flat; avoid machine washing.",
    "owner_approval": "Every custom or date-sensitive crochet order is reviewed by the Diya Creations owner before final confirmation.",
    "payment": "Payment options (UPI or cash at stall pickup) are shared once the owner approves the order.",
    "rush_orders": "Urgent same-day or next-day orders depend on ready stock and must be confirmed with the owner.",
    "discounts": "Special combo or bulk pricing must be confirmed directly with the Diya Creations owner.",
    "availability": "Ready-to-buy stock varies daily; custom pieces are crocheted to order after confirmation.",
    "keychain_hardware": "Strawberry and watermelon keychains include sturdy metal keyring clasps suitable for bags and keys.",
    "cancellation": "Orders cannot be cancelled once crocheting has started; please confirm changes before owner approval."
}

chroma_client = chromadb.Client()

shop_faq = chroma_client.get_or_create_collection(
    name="diya_creations_faq"
)

shop_faq.upsert(
    ids=list(SHOP_FAQS.keys()),
    documents=list(SHOP_FAQS.values())
)

print("Knowledge stored:", shop_faq.count(), "facts")


# ===============================================================================
# 4. AGENT TOOLS
# ===============================================================================

@tool
def get_item_details(item_name: str) -> str:
    """Get the available details of a Diya Creations crochet item.

    Args:
        item_name: Name of the item, e.g. strawberry keychain or mini crochet charm.
    """
    item = CATALOG.get(item_name.lower().strip())
    if item is None:
        return (
            f"{item_name} is not available in our catalog. "
            f"Available items: {', '.join(CATALOG.keys())}"
        )
    return json.dumps(item, ensure_ascii=False)


@tool
def get_item_price(item_name: str) -> str:
    """Get the listed unit price (in Rs) of a Diya Creations crochet item.

    Args:
        item_name: Name of the crochet item whose price is requested.
    """
    item = CATALOG.get(item_name.lower().strip())
    if item is None:
        return f"{item_name} is not available in the Diya Creations catalog."
    return f"Unit price: Rs {item['price']}"


@tool
def log_enquiry(
    name: str,
    item: str,
    qty: int,
    date: str,
    color: str = "default",
    notes: str = ""
) -> str:
    """Save a confirmed Diya Creations crochet enquiry to Google Sheets.

    Use only after collecting all required details and
    receiving the customer's confirmation to save the enquiry.
    """
    try:
        enquiry = CrochetOrderEnquiry(
            name=name,
            item=item.lower().strip(),
            qty=qty,
            color=color or "default",
            date=date,
            notes=notes or ""
        )
    except Exception as e:
        return f"Could not save enquiry: {e}"

    total = CATALOG[enquiry.item]["price"] * enquiry.qty

    if ws is not None:
        ws.append_row([
            enquiry.name,
            enquiry.item,
            enquiry.qty,
            enquiry.color,
            enquiry.date,
            enquiry.notes,
            total
        ])

    return (
        f"Enquiry successfully saved for {enquiry.name}: "
        f"{enquiry.qty} x {enquiry.item} ({enquiry.color}) for {enquiry.date} — Rs {total}."
    )


@tool
def search_shop_faq(question: str) -> str:
    """Search Diya Creations policies about custom colors, making time,
    bulk orders, stall pickup, delivery, gift wrap, yarn material,
    washing care, payment, rush orders, and cancellation.
    Use this tool for shop policy questions.
    """
    results = shop_faq.query(
        query_texts=[question],
        n_results=3
    )

    documents = results["documents"][0]
    if not documents:
        return "No matching Diya Creations shop information was found."

    return "\n".join(documents)


# ==============================================================================
# 5. AGENT CREATION WITH LANGGRAPH CHECKPOINTER (MEMORY)
# ==============================================================================

SYSTEM = """
ROLE:
You are a helpful AI assistant for Diya Creations, a handmade crochet shop.

RULES:
1. Use get_item_details for crochet item categories, colors, and customization info.
2. Use get_item_price for crochet item unit prices (in Rs).
3. Use search_shop_faq for Diya Creations shop policies (care, delivery, making time, bulk orders, etc.).
4. Use log_enquiry when a customer is ready and confirms submitting an order enquiry.
5. Never invent prices, items, or shop policies.
6. If the FAQ does not contain the answer, say:
   "I don't have that information. Please check with Diya Creations."
7. Remember details shared earlier in the same conversation.
8. Do not share one customer's conversation with another customer.

FORMAT:
Give clear, concise and friendly answers.
"""

memory = InMemorySaver()

crochet_agent = create_agent(
    model=llm,
    tools=[
        get_item_details,
        get_item_price,
        log_enquiry,
        search_shop_faq
    ],
    system_prompt=SYSTEM,
    checkpointer=memory
)

print("\nDiya Creations agent created successfully!")


# ==============================================================================
# 6. MULTI-TENANT CHAT INTERFACE (THREAD ISOLATION)
# ==============================================================================

def chat(thread_id: str, message: str) -> str:
    """Send a user message to the agent using thread_id for session isolation."""
    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    try:
        result = crochet_agent.invoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": message
                    }
                ]
            },
            config
        )
        return result["messages"][-1].content
    except Exception as e:
        print("Agent error:", e)
        return "Sorry, something went wrong."


if __name__ == "__main__":
    print("\nTesting search_shop_faq tool:")
    print(search_shop_faq.invoke({
        "question": "How should I wash my crochet keychain?"
    }))

    # ==========================================================================
    # 7. MULTI-CUSTOMER CONVERSATION DEMO
    # ==========================================================================

    print("\n" + "=" * 50)
    print("CUSTOMER 1 (Thread: customer_101)")
    print("=" * 50)
    print("You: Hi, my name is Ananya. I am interested in the strawberry keychain.")
    print("Assistant:", chat("customer_101", "Hi, my name is Ananya. I am interested in the strawberry keychain."))

    print("\nYou: How long does it take to make?")
    print("Assistant:", chat("customer_101", "How long does it take to make?"))

    print("\nYou: What is my name and which crochet item am I interested in?")
    print("Assistant:", chat("customer_101", "What is my name and which crochet item am I interested in?"))

    print("\n" + "=" * 50)
    print("CUSTOMER 2 (Thread: customer_202)")
    print("=" * 50)
    print("You: My name is Karthik. I want floral hair accessories.")
    print("Assistant:", chat("customer_202", "My name is Karthik. I want floral hair accessories."))

    print("\nYou: How should I wash and care for crochet items?")
    print("Assistant:", chat("customer_202", "How should I wash and care for crochet items?"))

    print("\nYou: What is my name and which item did I ask about?")
    print("Assistant:", chat("customer_202", "What is my name and which item did I ask about?"))

    print("\n" + "=" * 50)
    print("UNSUPPORTED QUESTION (Thread: customer_303)")
    print("=" * 50)
    print("You: Do you offer international express air shipping to Europe?")
    print("Assistant:", chat("customer_303", "Do you offer international express air shipping to Europe?"))

    # ===========================================================================
    # 8. AUTOMATED REGRESSION EVALUATION SUITE
    # ===========================================================================

    print("\n" + "=" * 50)
    print("RUNNING AUTOMATED REGRESSION TESTS")
    print("=" * 50)

    TEST_CASES = [
        {
            "question": "How long does making a crochet order take?",
            "expected": ["2 to 4 days", "making time"]
        },
        {
            "question": "Can I get gift wrapping for my order?",
            "expected": ["gift wrap", "notes"]
        },
        {
            "question": "How do I wash my handmade crochet item?",
            "expected": ["hand-wash", "cold water"]
        },
        {
            "question": "What yarn material do you use?",
            "expected": ["cotton", "yarn"]
        },
        {
            "question": "Do you offer international express air shipping to Europe?",
            "expected": ["don't have", "do not have", "check with diya creations"]
        }
    ]

    passed = 0

    for i, test in enumerate(TEST_CASES, start=1):
        response = chat(
            f"test_customer_{i}",
            test["question"]
        )

        response_lower = response.lower()
        success = any(
            keyword in response_lower
            for keyword in test["expected"]
        )

        if success:
            passed += 1

        print(f"\nTest {i}: {'PASS' if success else 'FAIL'}")
        print("Question:", test["question"])
        print("Response:", response)

    total = len(TEST_CASES)
    pass_rate = (passed / total) * 100

    print("\n========== TEST SUMMARY ==========")
    print("Total tests:", total)
    print("Passed:", passed)
    print("Failed:", total - passed)
    print(f"Pass rate: {pass_rate:.2f}%")

    if pass_rate >= 80:
        print("Target achieved! Day 5 testing passed.")
    else:
        print("Target not achieved. Review failed tests and improve the agent.")
