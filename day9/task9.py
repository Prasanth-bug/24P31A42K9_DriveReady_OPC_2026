# Install dependencies if needed:
# pip install -qU langchain langchain-groq langgraph chromadb python-dotenv pydantic python-telegram-bot gspread

# ==============================================================================
# DAY 9: CAPSTONE — DIYA CREATIONS MEETS TELEGRAM, GOOGLE SHEETS & GMAIL
#
# Combines all Day 9 adapters + the Day 8 supervisor team into one file:
# 1. Setup, Logging (team.log) & Groq LLM Initialization
# 2. Catalog, Hours, ChromaDB Persistent FAQ, Google Sheets (+ CSV fallback) & Gmail
# 3. Scoped Agent Tools (get_price, is_open, search_faq)
# 4. Worker Agents & Approval Gate (sales, marketing, owner_approval, operations, decline)
# 5. Shared-State Contract (TeamState), Supervisor (code rules + LLM) & LangGraph
# 6. Async Telegram Bot Adapter (/start, /myid, /menu, messages & Approve/Decline buttons)
# ==============================================================================

import asyncio
import csv
import json
import logging
import os
import smtplib
import uuid
from email.message import EmailMessage
from typing import Literal, Optional
from typing_extensions import TypedDict

import chromadb
import gspread
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ==============================================================================
# 1. SETUP, LOGGING & MODEL INITIALIZATION
# ==============================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(message)s",
    handlers=[logging.FileHandler("team.log"), logging.StreamHandler()],
)
logging.getLogger("httpx").setLevel(logging.WARNING)  # hide Telegram's polling noise
log = logging.getLogger("team")

load_dotenv()  # reads GROQ_API_KEY, TELEGRAM_BOT_TOKEN, etc. from .env

api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1")
if not api_key:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' in .env.")

os.environ["GROQ_API_KEY"] = api_key

llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)


# ==============================================================================
# 2. CATALOG, HOURS, CHROMADB, GOOGLE SHEETS (+ CSV BACKUP) & GMAIL
# ==============================================================================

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


def save_order_csv(order: dict, path: str = "data/orders.csv") -> None:
    """Append one owner-approved crochet order to the local CSV backup."""
    os.makedirs(os.path.dirname(path) or "data", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = ["name", "item", "qty", "color", "date", "notes", "total"]
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(order)


# Connect to Google Sheets via service account (optional if credentials.json/SHEET_ID not ready yet)
sheet = None
try:
    sheet_id = os.getenv("SHEET_ID", "").strip()
    if os.path.exists("credentials.json") and sheet_id:
        gc = gspread.service_account(filename="credentials.json")
        sheet = gc.open_by_key(sheet_id).sheet1
        log.info("sheets: connected to Google Sheet %s", sheet_id)
    else:
        log.warning("sheets: credentials.json or SHEET_ID missing; orders will save to CSV backup")
except Exception:
    log.exception("sheets: failed to connect; orders will fall back to CSV backup")


def save_order(order: dict) -> None:
    """Save approved crochet order to Google Sheets, falling back to CSV on failure."""
    row = [
        order["name"],
        order["item"],
        order["qty"],
        order.get("color", "default"),
        order["date"],
        order.get("notes", ""),
        order["total"],
    ]
    if sheet is None:
        save_order_csv(order)
        return
    try:
        sheet.append_row(row)
        log.info("sheets: row added for %s", order["name"])
    except Exception:
        log.exception("Sheets failed; saved to CSV instead")
        save_order_csv(order)


def send_email(to: str, subject: str, body: str) -> None:
    """Send an invoice email via Gmail SMTP_SSL using an App Password."""
    gmail_user = os.getenv("GMAIL_ADDRESS", "").strip()
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD", "").strip()
    if not to or not gmail_user or not gmail_pass:
        log.warning("gmail: skipped sending '%s' (missing GMAIL_ADDRESS, GMAIL_APP_PASSWORD, or recipient)", subject)
        return

    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = gmail_user, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(gmail_user, gmail_pass)
            server.send_message(msg)
        log.info("gmail: sent '%s'", subject)
    except Exception:
        log.exception("Email failed")  # order is already saved; don't stop the team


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
    """Persist approved crochet order to Sheets/CSV, email invoice to owner, and reply."""
    o = state["order"]
    save_order(o)
    color_part = f" ({o['color']})" if o.get("color") and o["color"] != "default" else ""
    notes_part = f" · notes: {o['notes']}" if o.get("notes") else ""
    invoice = (
        f"INVOICE · Diya Creations\n"
        f"{o['name']} · {o['qty']} x {o['item']}{color_part} · date {o['date']}{notes_part}\n"
        f"Total: Rs {o['total']}"
    )
    owner_email = os.getenv("OWNER_EMAIL", "").strip()
    send_email(owner_email, f"Invoice: {o['name']} · Rs {o['total']}", invoice)
    log.info("operations: saved and invoiced Rs %s", o["total"])
    return {
        "invoice": invoice,
        "reply": f"Confirmed, {o['name']}!\n{invoice}",
        "done": state.get("done", []) + ["operations"],
    }


def decline(state: dict) -> dict:
    """Handle owner rejection without saving or emailing."""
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
    message: str    # written by: Telegram adapter    | read by: supervisor, sales, marketing
    reply: str      # written by: each worker agent   | read by: Telegram adapter (sent to user)
    order: dict     # written by: sales ONLY          | read by: owner_approval, operations
    approved: bool  # written by: owner_approval ONLY | read by: supervisor, after_approval
    invoice: str    # written by: operations ONLY     | read by: Telegram adapter & Gmail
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
# 6. TELEGRAM BOT ADAPTER (ASYNC HANDLERS + INLINE OWNER APPROVAL)
# ==============================================================================

OWNER_CHAT_ID = int(os.getenv("OWNER_CHAT_ID", "0"))
pending = {}  # thread_id -> customer chat id


def run_team(payload, tid: str) -> dict:
    """Run the synchronous LangGraph team in a worker thread with recursion guard."""
    config = {"configurable": {"thread_id": tid}, "recursion_limit": 15}
    return graph.invoke(payload, config)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi! I'm the Diya Creations helper. Ask about our handmade crochet items, "
        "use /menu for prices, or place an order!"
    )


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Your chat id is {update.effective_chat.id}")


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lines = ["Diya Creations Menu (prices in Rs):"]
    for item_name, price in CATALOG.items():
        lines.append(f"- {item_name.title()}: Rs {price}")
    await update.message.reply_text("\n".join(lines))


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    chat_id = update.effective_chat.id
    text = update.message.text.strip()

    # Identity comes from Telegram chat_id, never from typed text
    if text.lower().startswith("owner:"):
        text = text[6:].strip()
    if OWNER_CHAT_ID and chat_id == OWNER_CHAT_ID:
        text = "Owner: " + text

    tid = str(uuid.uuid4())
    is_owner = bool(OWNER_CHAT_ID and chat_id == OWNER_CHAT_ID)
    log.info("telegram: new request from %s", "owner" if is_owner else "customer")

    try:
        result = await asyncio.to_thread(run_team, {"message": text, "done": []}, tid)
    except GraphRecursionError:
        await update.message.reply_text(
            "Sorry, that took longer than expected. The owner will reply personally."
        )
        return
    except Exception:
        log.exception("team error")
        await update.message.reply_text(
            "Sorry, something went wrong. Please try again in a minute."
        )
        return

    if "__interrupt__" in result:
        o = result["__interrupt__"][0].value["order"]
        if not OWNER_CHAT_ID:
            await update.message.reply_text(
                "Order captured, but OWNER_CHAT_ID is not set yet. Send /myid from the owner's phone."
            )
            return

        pending[tid] = chat_id
        buttons = InlineKeyboardMarkup([[
            InlineKeyboardButton("Approve", callback_data=f"yes|{tid}"),
            InlineKeyboardButton("Decline", callback_data=f"no|{tid}"),
        ]])
        await context.bot.send_message(
            OWNER_CHAT_ID,
            (
                f"New crochet order:\n"
                f"{o['name']} · {o['qty']} x {o['item']} · color={o['color']} · "
                f"date={o['date']} · notes={o['notes'] or '-'} · Rs {o['total']}"
            ),
            reply_markup=buttons,
        )

    await update.message.reply_text(result.get("reply", "Thanks! We'll get back to you."))


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if not OWNER_CHAT_ID or query.from_user.id != OWNER_CHAT_ID:
        return

    answer, tid = query.data.split("|", 1)
    customer = pending.pop(tid, None)
    if customer is None:
        await query.edit_message_text("Already handled.")
        return

    result = await asyncio.to_thread(run_team, Command(resume=answer), tid)
    status_label = "\nApproved" if answer == "yes" else "\nDeclined"
    await query.edit_message_text(query.message.text + status_label)
    await context.bot.send_message(customer, result["reply"])


def main() -> None:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN not found. Set it in .env.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
