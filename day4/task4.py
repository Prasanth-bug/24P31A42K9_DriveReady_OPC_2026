# Install dependencies if needed: pip install -qU langchain langchain-groq gspread python-dotenv

import os
import json
from typing import Literal, Optional
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from langchain_groq import ChatGroq
from langchain.tools import tool
from langchain.agents import create_agent

load_dotenv()

# Groq API key (supports Google Colab Secrets or local .env / environment variables)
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

# Google Sheets authentication (optional if running locally without Google credentials)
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


# ==========================================
# 1. DIYA CREATIONS CROCHET CATALOG
# ==========================================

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


# ==========================================
# 2. PYDANTIC CROCHET ORDER ENQUIRY MODEL
# ==========================================

class CrochetOrderEnquiry(BaseModel):
    """A customer crochet order enquiry collected for Diya Creations."""

    name: str = Field(
        description="Customer's first name"
    )

    item: Literal[
        "strawberry keychain",
        "watermelon keychain",
        "mini crochet charm",
        "floral hair accessory"
    ] = Field(
        description="Selected crochet item from the Diya Creations catalog"
    )

    qty: int = Field(
        ge=1,
        description="Number of handmade items requested"
    )

    color: Optional[str] = Field(
        default="default",
        description="Requested yarn color or variation (e.g., pink, red, pastel, or 'default')"
    )

    date: str = Field(
        description="Needed-by or pickup/delivery date stated by the customer"
    )

    notes: Optional[str] = Field(
        default="",
        description="Extra customization details (e.g., pearl ends, gift wrap, stall pickup)"
    )


# ==========================================
# 3. TOOL 1: GET ITEM DETAILS
# ==========================================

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


# ==========================================
# 4. TOOL 2: GET ITEM PRICE
# ==========================================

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


# ==========================================
# 5. TOOL 3: SAVE CUSTOMER ENQUIRY
# ==========================================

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


# ==========================================
# SYSTEM PROMPT
# ==========================================

SYSTEM = """
ROLE:
You are a friendly and professional AI Crochet Shop Assistant for Diya Creations.

FACTS:
Available Diya Creations catalog:
{catalogue}

RULES:

1. Help customers explore handmade crochet items.

2. Always use get_item_details when customers ask
   about item categories, yarn colors, or customization.

3. Always use get_item_price when customers ask
   about item prices.

4. Compare different crochet items using their actual
   catalog information.

5. Recommend items based on customer budget,
   occasion, and color preference.

6. Never invent prices, items, or making timelines.

7. If information is unavailable, politely ask
   the customer to confirm with Diya Creations.

8. Remember customer details during the conversation.

9. Collect the following information for an order enquiry:
   - Customer name
   - Selected crochet item
   - Quantity
   - Yarn color preference (or 'default')
   - Needed-by / pickup date
   - Any customization notes (optional)

10. Ask for missing required information before saving.

11. Ask the customer for confirmation before
    saving their enquiry.

12. Use log_enquiry only after confirmation
    and successful validation.

13. Never promise instant dispatch or guaranteed custom slots
    without owner confirmation. The tool only logs enquiries.

14. Respond in English or Telugu based on the customer.

FORMAT:
Keep responses short, clear and friendly.
"""

SYSTEM = SYSTEM.format(
    catalogue=json.dumps(CATALOG, indent=2, ensure_ascii=False)
)


# ==========================================
# CREATE AGENT
# ==========================================

agent = create_agent(
    model=llm,
    tools=[
        get_item_details,
        get_item_price,
        log_enquiry
    ],
    system_prompt=SYSTEM
)


# ==========================================
# CHAT MEMORY
# ==========================================

history = []


def chat(user_text: str) -> str:
    global history

    try:
        result = agent.invoke({
            "messages": history + [
                {
                    "role": "user",
                    "content": user_text
                }
            ]
        })

        history = result["messages"]
        return history[-1].content

    except Exception as e:
        print("Agent error:", e)
        return (
            "Sorry, I am unable to process your request "
            "right now. Please try again."
        )


if __name__ == "__main__":
    # ==========================================
    # INTERACTIVE CHAT
    # ==========================================

    print("Welcome to Diya Creations Crochet Assistant!")
    print("Type 'exit' or 'bye' to stop.\n")

    while True:
        user_text = input("You: ")

        if user_text.lower().strip() in ("exit", "bye", "quit"):
            print("Assistant: Thank you for visiting Diya Creations!")
            break

        if user_text.lower().strip() == "reset":
            history = []
            print("Assistant: Conversation restarted.")
            continue

        print("Assistant:", chat(user_text))

    # ==========================================
    # STRUCTURED OUTPUT
    # ==========================================

    structured_llm = llm.with_structured_output(CrochetOrderEnquiry)

    # ==========================================
    # TEST WITH MESSY CUSTOMER MESSAGES
    # ==========================================

    MESSAGES = [
        """
        Hi, I'm Ananya. I want 2 strawberry keychains in pastel pink.
        Need them by Saturday, please gift wrap!
        """,

        """
        My name is Karthik. Looking for 3 mini crochet charms
        in yellow and lavender for college stall pickup on Friday.
        """,

        """
        Hello, I'm Meera. Can I get 1 floral hair accessory
        in white with pearl ends by next Monday?
        """,

        """
        I'm Rohit. Need 4 watermelon keychains for return gifts
        by 15th Dec, default colors are fine.
        """,

        """
        Name: Divya.
        Item: Mini crochet charm.
        Qty: 5.
        Color: Pastel.
        Date: Next week.
        Notes: Add small thank-you tags.
        """
    ]

    print("\nSTRUCTURED OUTPUT TESTS")

    for i, message in enumerate(MESSAGES, 1):
        try:
            result = structured_llm.invoke(
                "Extract the Diya Creations crochet order details:\n" + message
            )
            print(f"\nTEST {i}")
            print(result.model_dump())
        except Exception as e:
            print(f"TEST {i} ERROR:", e)
