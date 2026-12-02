from typing import Literal, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt
from tools import llm, CATALOG, save_order


class CrochetOrder(BaseModel):
    """A handmade crochet order from Diya Creations."""

    name: str = Field(description="Customer's first name")
    item: Literal[
        "strawberry keychain",
        "watermelon keychain",
        "mini crochet charm",
        "floral hair accessory",
    ] = Field(
        description=(
            "Match to closest product: strawberry keychain (bus1), "
            "watermelon keychain (bus2), mini crochet charm/plushie (bus3), "
            "or floral/petal hair tie/accessory (bus4)"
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
        description="Any extra customization details (e.g., pearl ends, gift wrap, stall pickup)",
    )


class CrochetShopState(TypedDict, total=False):
    message: str
    order: dict
    approved: bool
    reply: str


extractor = llm.with_structured_output(CrochetOrder)


def sales(state: CrochetShopState) -> dict:
    """Extract order details and calculate total from CATALOG."""
    parsed = extractor.invoke(state["message"])
    data = parsed.model_dump()
    data["color"] = data["color"] or "default"
    data["notes"] = data["notes"] or ""
    data["total"] = CATALOG[parsed.item] * parsed.qty
    return {"order": data}


def owner_approval(state: CrochetShopState) -> dict:
    """Pause graph execution and wait for owner approval."""
    decision = interrupt({"question": "Approve this crochet order?", "order": state["order"]})
    return {"approved": str(decision).strip().lower() in ("yes", "y")}


def operations(state: CrochetShopState) -> dict:
    """Save approved order and return confirmation."""
    o = state["order"]
    save_order(o)
    color_part = f" ({o['color']})" if o.get("color") and o["color"] != "default" else ""
    return {
        "reply": (
            f"Confirmed, {o['name']}! {o['qty']} x {o['item']}{color_part} "
            f"for {o['date']} — Rs {o['total']}."
        )
    }


def decline(state: CrochetShopState) -> dict:
    return {
        "reply": (
            "Thanks for reaching out to Diya Creations! We can't confirm that order "
            "automatically right now—we'll check yarn/making time and get back to you soon."
        )
    }


def after_approval(state: CrochetShopState) -> str:
    return "operations" if state["approved"] else "decline"


builder = StateGraph(CrochetShopState)
builder.add_node("sales", sales)
builder.add_node("owner_approval", owner_approval)
builder.add_node("operations", operations)
builder.add_node("decline", decline)

builder.add_edge(START, "sales")
builder.add_edge("sales", "owner_approval")
builder.add_conditional_edges(
    "owner_approval",
    after_approval,
    {"operations": "operations", "decline": "decline"},
)
builder.add_edge("operations", END)
builder.add_edge("decline", END)

graph = builder.compile(checkpointer=InMemorySaver())