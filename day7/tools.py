import csv
import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()  # reads GROQ_API_KEY from .env
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)

# Update these placeholder prices (in Rs) to match your stall's actual pricing
CATALOG = {
    "strawberry keychain": 150,
    "watermelon keychain": 150,
    "mini crochet charm": 120,
    "floral hair accessory": 180,
}


def save_order(order: dict, path: str = "data/orders.csv") -> None:
    """Append one approved crochet order to the orders CSV file."""
    os.makedirs("data", exist_ok=True)
    is_new = not os.path.exists(path)
    fieldnames = ["name", "item", "qty", "color", "date", "notes", "total"]
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if is_new:
            writer.writeheader()
        writer.writerow(order)