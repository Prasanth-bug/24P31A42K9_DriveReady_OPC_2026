# Install dependencies if needed:
# pip install -qU langchain langchain-groq langgraph chromadb python-dotenv pydantic

# ==============================================================================
# DAY 8: AN AI WORKFORCE WITH A SUPERVISOR (DIYA CREATIONS)
#
# Combines all components into one runnable file:
# 1. Setup, Logging (team.log) & Groq LLM Initialization
# 2. Catalog, Stall Hours, ChromaDB Persistent FAQ Store & CSV Persistence
# 3. Scoped Agent Tools (get_price, is_open, search_faq)
# 4. Worker Agents & Approval Gate (sales, marketing, owner_approval, operations, decline)
# 5. Shared-State Contract (TeamState), Supervisor (code rules + LLM) & LangGraph
# 6. CLI Entry Point with Owner Approval Interrupts & Recursion Limit Guard
# ==============================================================================

import csv
import json
import logging
import os
import uuid
from typing import Literal, Optional
from typing_extensions import TypedDict

import chromadb
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

# ==============================================================================
# 1. SETUP, LOGGING & MODEL INITIALIZATION
# ==============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log"), logging.StreamHandler()],
)
log = logging.getLogger("team")

load_dotenv()  # reads GROQ_API_KEY from .env

try:
    from google.colab import userdata
    api_key = userdata.get("agent1") or userdata.get("GROQ_API_KEY")
except ImportError:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1")

if not api_key:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' or 'agent1'.")

os.environ["GROQ_API_KEY"] = api_key

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)


# ==============================================================================
# 2. CATALOG, HOURS, CHROMADB VECTOR STORE & CSV STORAGE
# ==============================================================================

# Product menu and unit prices (in Rs) for Diya Creations
CATALOG = {
    "strawberry keychain": 150,
    "watermelon keychain": 150,
    "mini crochet charm": 120,
    "floral hair accessory": 180,
}

HOURS = {
    "monday": "10 am to 6 pm",
    "tuesday": "10 am to 6 pm",
    "wednesday": "10 am to 6 pm",
    "thursday": "10 am to 6 pm",
    "friday": "10 am to 6 pm",
    "saturday": "10 am to 6 pm",
    "sunday": "closed for stall pickup (online enquiries open)",
}

FAQS = {
    "delivery": "Local delivery is available for Rs 40, and free for orders above Rs 800.",
    "payment": "We accept UPI and cash at stall pickup. Payment details are shared after owner approval.",
    "cancellation": "Cancellation is free before crocheting begins; once crafting starts, orders cannot be cancelled.",
    "custom_colors": "Custom yarn colors (pink, red, pastel, yellow, lavender) depend on current yarn stock.",
    "making_time": "Handmade crochet items typically require 2 to 4 days of making time.",
    "bulk_orders": "Bulk and return-gift orders (5+ items) need advance notice and owner confirmation.",
    "stall_pickup": "Free pickup is available at the Diya Creations stall Monday to Saturday, 10 am to 6 pm.",
    "gift_wrap": "Simple gift wrapping or thank-you tags can be added if requested in the order notes.",
    "custom_notes": "Small customizations such as pearl ends on floral hair accessories can be requested in notes.",
    "yarn_material": "All items are handmade using soft, skin-friendly cotton and milk-cotton yarn.",
    "washing_care": "Gently hand-wash in cold water and air-dry flat; do not machine wash.",
    "discounts": "Combo or bulk-order discounts require the Diya Creations owner's approval.",
}


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one owner-approved crochet order to the orders CSV file."""
    os.makedirs(os.path.dirname(path) or "data", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = ["name", "item", "qty", "color", "date", "notes", "total"]
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(order)


client = chromadb.PersistentClient(path="data/chroma")
faq = client.get_or_create_collection(name="diya_creations_faq")
faq.upsert(ids=list(FAQS.keys()), documents=list(FAQS.values()))


# ==============================================================================
# 3. AGENT TOOLS
# ==============================================================================

@tool
def get_price(item: str, qty: int = 1) -> str:
    """Get the total price in rupees for a quantity of one Diya Creations crochet item.

    Args:
        item: Catalog item, e.g. "strawberry keychain", "watermelon keychain",
              "mini crochet charm", or "floral hair accessory".
        qty: How many items the customer wants.
    """
    price = CATALOG.get(item.lower().strip())
    if price is None:
        return f"'{item}' is not in our catalog. We have: {', '.join(CATALOG)}."
    return f"{qty} x {item} = Rs {price * qty}"


@tool
def is_open(day: str) -> str:
    """Check Diya Creations stall pickup hours for a day of the week, e.g. 'saturday'."""
    hours = HOURS.get(day.lower().strip())
    return f"Stall pickup on {day}: {hours}." if hours else f"'{day}' is not a day of the week."


@tool
def search_faq(question: str) -> str:
    """Search Diya Creations policies and FAQs: delivery, payment, cancellation,
    custom colors, making time, bulk orders, stall pickup, gift wrap, yarn material,
    and washing care. Use for rules or policies, not for prices or stall hours.
    """
    results = faq.query(query_texts=[question], n_results=3)
    docs = results["documents"][0] if results and results.get("documents") else []
    return "\n".join(docs) if docs else "No matching policy found. Please check with the owner."


# ==============================================================================
# 4. WORKER AGENTS & ORDER EXTRACTION SCHEMAS
# ==============================================================================

class CrochetOrder(BaseModel):
    """A handmade crochet order for Diya Creations."""

    name: str = Field(description="Customer's first name")
    item: Literal[
        "strawberry keychain",
        "watermelon keychain",
        "mini crochet charm",
        "floral hair accessory",
    ] = Field(
        description=(
            "Match to closest product: strawberry keychain, watermelon keychain, "
            "mini crochet charm, or floral hair accessory"
        )
    )
    qty: int = Field(description="Number of items requested", ge=1)
    color: Optional[str] = Field(
        default="default",
        description="Requested yarn color or variation (e.g., pink, red, pastel, or 'default')",
    )
    date: str = Field(description="Needed-by or pickup/delivery date as stated by the customer")
    notes: Optional[str] = Field(
        default="",
        description="Extra customization details (e.g., pearl ends, gift wrap, stall pickup)",
    )


class OrderCheck(BaseModel):
    complete: bool = Field(
        description="True only if name, crochet item, quantity and needed-by/pickup date are ALL given"
    )
    order: Optional[CrochetOrder] = Field(
        default=None,
        description="Fill only when complete is true",
    )


SALES_PROMPT = """You are Sales & Support for Diya Creations, a handmade crochet shop.
Use get_price, is_open and search_faq; never guess prices or policies.
If the customer wants to order, make sure you have name, crochet item, quantity, and needed-by/pickup date
(color and customization notes are optional); ask politely for anything missing.
When an order is complete, state the total in Rs and say the owner will confirm it. Under 60 words."""

sales_agent = create_agent(
    model=llm,
    tools=[get_price, is_open, search_faq],
    system_prompt=SALES_PROMPT,
)
checker = llm.with_structured_output(OrderCheck)


def sales(state: dict) -> dict:
    """Handle customer support questions and extract complete crochet orders."""
    result = sales_agent.invoke({"messages": [{"role": "user", "content": state["message"]}]})
    update = {
        "reply": result["messages"][-1].content,
        "done": state.get("done", []) + ["sales"],
    }
    check = checker.invoke(state["message"])
    if check.complete and check.order:
        o = check.order.model_dump()
        o["color"] = o["color"] or "default"
        o["notes"] = o["notes"] or ""
        o["total"] = CATALOG[o["item"]] * o["qty"]
        update["order"] = o
    log.info("sales: order=%s", update.get("order"))
    return update


def marketing(state: dict) -> dict:
    """Draft short, warm promotional posts for the Diya Creations owner to review."""
    post = llm.invoke([
        (
            "system",
            "You write short, warm Instagram posts for Diya Creations, a handmade crochet studio "
            "(strawberry & watermelon keychains, mini crochet charms, floral hair accessories). "
            "Under 40 words. Never invent prices or offers the owner didn't give.",
        ),
        ("human", state["message"]),
    ]).content
    log.info("marketing: draft post written")
    return {
        "post": post,
        "reply": "Draft post for you to review:\n" + post,
        "done": state.get("done", []) + ["marketing"],
    }


def owner_approval(state: dict) -> dict:
    """Pause graph execution and wait for Diya Creations owner approval."""
    decision = interrupt({"question": "Approve this crochet order?", "order": state["order"]})
    approved = str(decision).strip().lower() in ("yes", "y")
    log.info("owner_approval: approved=%s", approved)
    return {"approved": approved}


def operations(state: dict) -> dict:
    """Persist approved crochet order to CSV and generate customer invoice."""
    o = state["order"]
    save_order(o)
    color_part = f" ({o['color']})" if o.get("color") and o["color"] != "default" else ""
    notes_part = f" · notes: {o['notes']}" if o.get("notes") else ""
    invoice = (
        f"INVOICE · Diya Creations\n"
        f"{o['name']} · {o['qty']} x {o['item']}{color_part} · date {o['date']}{notes_part}\n"
        f"Total: Rs {o['total']}"
    )
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {
        "invoice": invoice,
        "reply": f"Confirmed, {o['name']}!\n{invoice}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Handle owner rejection without saving to orders.csv."""
    log.info("decline: owner said no")
    return {
        "reply": (
            "Thanks for reaching out to Diya Creations! We can't confirm that order "
            "automatically right now—we'll check yarn/making time and get back to you soon."
        )
    }


# ==============================================================================
# 5. SHARED-STATE CONTRACT, SUPERVISOR & LANGGRAPH WORKFLOW
# ==============================================================================

class TeamState(TypedDict, total=False):
    message: str    # written by: CLI loop            | read by: supervisor, sales, marketing
    reply: str      # written by: each worker agent   | read by: CLI loop (sent to user)
    order: dict     # written by: sales ONLY          | read by: owner_approval, operations
    approved: bool  # written by: owner_approval ONLY | read by: supervisor, after_approval
    invoice: str    # written by: operations ONLY     | read by: CLI loop
    post: str       # written by: marketing ONLY      | read by: owner via reply
    done: list      # appended by: each worker agent  | read by: supervisor
    next: str       # written by: supervisor ONLY     | read by: route edge


class Decision(BaseModel):
    next: Literal["marketing", "sales", "operations", "FINISH"]
    reason: str = Field(description="One short reason")


SUPERVISOR_PROMPT = """You manage the Diya Creations crochet shop team. Choose who works next.
- marketing: the OWNER asks for a post, caption, offer or promotion text (messages starting "Owner:").
- sales: a CUSTOMER asks a question or wants to place a crochet order.
- operations: a complete order exists (has_order is true) and hasn't been processed yet.
- FINISH: the request has been fully handled.
Each worker acts at most once per request."""

decider = llm.with_structured_output(Decision)


def supervisor(state: TeamState) -> dict:
    """Decide the next worker using hard code rules first, then LLM judgement."""
    done = state.get("done", [])
    if "approved" in state:
        nxt, why = "FINISH", "order handled"
    elif "marketing" in done:
        nxt, why = "FINISH", "post drafted"
    elif "sales" in done and not state.get("order"):
        nxt, why = "FINISH", "customer answered"
    else:
        summary = {
            "message": state["message"],
            "done": done,
            "has_order": "order" in state,
        }
        d = decider.invoke([
            ("system", SUPERVISOR_PROMPT),
            ("human", json.dumps(summary)),
        ])
        nxt, why = d.next, d.reason

    log.info("supervisor -> %s (%s)", nxt, why)
    return {"next": nxt}


def route(state: TeamState) -> str:
    return state["next"]


def after_approval(state: TeamState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(TeamState)
for name, fn in [
    ("supervisor", supervisor),
    ("sales", sales),
    ("marketing", marketing),
    ("owner_approval", owner_approval),
    ("operations", operations),
    ("decline", decline),
]:
    builder.add_node(name, fn)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route,
    {
        "sales": "sales",
        "marketing": "marketing",
        "operations": "owner_approval",  # operations ALWAYS goes through the owner
        "FINISH": END,
    },
)
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
for name in ["sales", "marketing", "operations", "decline"]:
    builder.add_edge(name, "supervisor")  # everyone reports back

graph = builder.compile(checkpointer=InMemorySaver())


# ==============================================================================
# 6. INTERACTIVE CLI ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    print("Diya Creations AI Team")
    print("Type a customer message, or start with 'Owner:' for owner requests. 'quit' to stop.")

    while True:
        msg = input("\n> ").strip()
        if msg.lower() == "quit":
            break

        config = {
            "configurable": {"thread_id": str(uuid.uuid4())},
            "recursion_limit": 15,
        }

        try:
            result = graph.invoke({"message": msg, "done": []}, config)
            if "__interrupt__" in result:
                o = result["__interrupt__"][0].value["order"]
                print(
                    f"OWNER (Diya Creations), approve? {o['name']} · "
                    f"{o['qty']} x {o['item']} · color={o['color']} · "
                    f"date={o['date']} · notes={o['notes'] or '-'} · Rs {o['total']}"
                )
                result = graph.invoke(Command(resume=input("yes / no: ")), config)
            print("Bot:", result["reply"])
        except GraphRecursionError:
            print("Bot: Sorry, that took longer than expected. The owner will reply personally.")
        except Exception:
            log.exception("error")
            print("Bot: Sorry, something went wrong. Please try again.")
