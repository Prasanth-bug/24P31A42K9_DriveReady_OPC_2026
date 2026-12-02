# Install dependencies if needed: pip install -qU langchain langchain-groq langgraph langchain-core python-dotenv

# ==============================================================================
# DAY 6: WORKFLOWS, PLANNING AND LANGGRAPH (DIYA CREATIONS)
#
# Key Architectural Concepts:
# 1. State Definition: TypedDict (CrochetShopState) acting as the shared "job card".
# 2. Structured Intent Classification: Pydantic model with Literal choices.
# 3. Dedicated Agent Specialists:
#    - FAQ Agent: Handles Diya Creations policies, prices, and stall/making info.
#    - Order Agent: Handles crochet orders with catalog pricing and order logging.
# 4. LangGraph Workflow:
#    - START -> classify node -> conditional edges (route function) -> {order, faq, other} -> END.
# 5. Dual Classifier Demo:
#    - Structured output classifier (llm.with_structured_output).
#    - Pure prompt text-based classifier for comparison.
# 6. Stream Execution & Mermaid Graph Visualization.
# ==============================================================================

import os
from typing import Literal
from typing_extensions import TypedDict
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from langchain_groq import ChatGroq
from langchain_core.tools import tool
from langgraph.graph import StateGraph, START, END
from langchain.agents import create_agent

load_dotenv()

# ==============================================================================
# 1. SETUP & MODEL INITIALIZATION
# ==============================================================================

try:
    from google.colab import userdata
    api_key = userdata.get("agent1") or userdata.get("agent") or userdata.get("GROQ_API_KEY") or ""
except ImportError:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1") or os.getenv("agent") or ""

os.environ["GROQ_API_KEY"] = api_key

if not os.environ["GROQ_API_KEY"]:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' or 'agent1'.")

llm = ChatGroq(
    model="openai/gpt-oss-20b",
    temperature=0.3
)

# ==============================================================================
# 2. STATE DEFINITION & STRUCTURED CLASSIFIER
# ==============================================================================

# Shared state schema (job card) that travels between graph nodes (expanded in Day 7)
class CrochetShopState(TypedDict):
    message: str   # The incoming customer query
    intent: str    # Populated by the classifier node ("order", "faq", or "other")
    reply: str     # Populated by the downstream handler node


class Intent(BaseModel):
    intent: Literal["order", "faq", "other"] = Field(
        description=(
            "order: customer wants to place a handmade crochet order; "
            "faq: customer asks about prices, yarn colors, making time, or policies; "
            "other: greetings or unrelated messages"
        )
    )


classifier = llm.with_structured_output(Intent)

print("State schema and structured classifier initialized!")

# ==============================================================================
# 3. SPECIALIST AGENT TOOLS & AGENT DEFINITIONS
# ==============================================================================

CATALOG = {
    "strawberry keychain": 150,
    "watermelon keychain": 150,
    "mini crochet charm": 120,
    "floral hair accessory": 180,
}


@tool
def search_faq(query: str) -> str:
    """Search for Diya Creations crochet shop FAQ policies."""
    return (
        "Handmade crochet items take 2 to 4 days to craft. "
        "Local delivery is Rs 40 (free above Rs 800), or free pickup at the Diya Creations stall. "
        "Custom yarn colors and small notes (like pearl ends or gift wrap) are available."
    )


@tool
def get_price(item_name: str) -> str:
    """Get the price (in Rs) for a specific Diya Creations crochet item."""
    price = CATALOG.get(item_name.lower().strip())
    if price is None:
        return "Price: Contact Diya Creations for custom items."
    return f"Rs {price}"


@tool
def is_open() -> str:
    """Check Diya Creations stall timings and order availability."""
    return "Diya Creations accepts online enquiries daily; stall pickup is Monday to Saturday 10 AM to 6 PM."


@tool
def log_order(name: str, item: str, qty: int, date: str, color: str = "default", notes: str = "") -> str:
    """Save a confirmed Diya Creations crochet order."""
    unit_price = CATALOG.get(item.lower().strip(), 0)
    total = unit_price * qty
    return (
        f"Order logged for {name}: {qty} x {item} (color={color}, notes={notes or '-'}) "
        f"for {date} — Rs {total}!"
    )


FAQ_PROMPT = """
You are the FAQ assistant for Diya Creations, a handmade crochet shop.

Use search_faq for shop policies (making time, delivery, custom yarn colors).
Use get_price for crochet item prices.
Use is_open for stall pickup timings.

Never invent information.
If information is unavailable, say:
I'll check with the Diya Creations owner.
Keep answers concise.
"""

ORDER_PROMPT = """
You are the order assistant for Diya Creations, a handmade crochet shop.

Available items: strawberry keychain, watermelon keychain, mini crochet charm, floral hair accessory.
Use get_price to calculate prices in Rs.

Before saving an order, collect:
1. Customer name
2. Crochet item
3. Quantity
4. Needed-by / pickup date
(Optional: preferred yarn color and customization notes)

Do not save incomplete orders.
Use log_order only after collecting all required details.
Confirm the order details after saving.
"""

faq_agent = create_agent(
    model=llm,
    tools=[search_faq, get_price, is_open],
    system_prompt=FAQ_PROMPT
)

order_agent = create_agent(
    model=llm,
    tools=[get_price, log_order],
    system_prompt=ORDER_PROMPT
)

print("Specialist agents (FAQ Agent and Order Agent) created successfully!")

# ==============================================================================
# 4. LANGGRAPH NODES & ROUTING LOGIC
# ==============================================================================


def classify(state: CrochetShopState) -> dict:
    result = classifier.invoke(state["message"])
    return {"intent": result.intent}


def ask_agent(agent, message: str) -> str:
    result = agent.invoke({
        "messages": [
            {"role": "user", "content": message}
        ]
    })
    return result["messages"][-1].content


def answer_faq(state: CrochetShopState) -> dict:
    response = ask_agent(faq_agent, state["message"])
    return {"reply": response}


def take_order(state: CrochetShopState) -> dict:
    response = ask_agent(order_agent, state["message"])
    return {"reply": response}


def other(state: CrochetShopState) -> dict:
    return {
        "reply": (
            "Hello from Diya Creations! "
            "I can help with handmade crochet keychains, charms, hair accessories, prices, and orders."
        )
    }


def route(state: CrochetShopState) -> str:
    return state["intent"]


# ==============================================================================
# 5. WORKFLOW GRAPH ASSEMBLY & COMPILATION
# ==============================================================================

builder = StateGraph(CrochetShopState)

builder.add_node("classify", classify)
builder.add_node("faq", answer_faq)
builder.add_node("order", take_order)
builder.add_node("other", other)

builder.add_edge(START, "classify")

builder.add_conditional_edges(
    "classify",
    route,
    {
        "order": "order",
        "faq": "faq",
        "other": "other"
    }
)

builder.add_edge("faq", END)
builder.add_edge("order", END)
builder.add_edge("other", END)

graph = builder.compile()

print("LangGraph workflow compiled successfully!")

try:
    from IPython.display import Image, display
    display(Image(graph.get_graph().draw_mermaid_png()))
except Exception:
    print("\nMermaid ASCII Graph:")
    print(graph.get_graph().draw_mermaid())


# ==============================================================================
# 6. ALTERNATIVE TEXT-BASED PROMPT CLASSIFIER
# ==============================================================================

def classify_message(message: str) -> str:
    """Prompt-based text classifier as an alternative to structured output."""
    response = llm.invoke([
        {
            "role": "system",
            "content": """
            Classify the customer message into exactly ONE category.

            order = customer wants to place or modify a crochet order.
            faq = customer asks about prices, timings, yarn colors, or shop policies.
            other = greetings or unrelated messages.

            Return ONLY one word:
            order, faq, or other.
            """
        },
        {
            "role": "user",
            "content": message
        }
    ])

    intent = response.content.strip().lower()

    if "order" in intent:
        return "order"
    elif "faq" in intent:
        return "faq"
    else:
        return "other"


if __name__ == "__main__":
    # ==========================================================================
    # 7. STREAMING EXECUTION DEMO
    # ==========================================================================

    test_messages = [
        "What are your stall pickup timings and delivery charges?",
        "I want to order 2 strawberry keychains in pink for Saturday.",
        "Hi there, good morning!"
    ]

    stream_log = []

    for msg in test_messages:
        print("\n" + "=" * 50)
        print("CUSTOMER:", msg)
        print("=" * 50)

        for step in graph.stream(
            {"message": msg},
            stream_mode="updates"
        ):
            print("GRAPH UPDATE:", step)
            stream_log.append({
                "customer_message": msg,
                "graph_update": step
            })

    print("\nAll workflow tests completed!")
    print(f"Total graph step updates: {len(stream_log)}")

    print("\nText-based classifier demo:")
    for msg in test_messages:
        print(f"'{msg}' -> Intent: {classify_message(msg)}")
