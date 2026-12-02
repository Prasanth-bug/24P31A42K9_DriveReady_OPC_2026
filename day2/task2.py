import os
import json
import functools
from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, AuthenticationError, APIConnectionError

load_dotenv()

try:
    from google.colab import userdata
    api_key = userdata.get("agent1") or userdata.get("GROQ_API_KEY")
except ImportError:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1")

if not api_key:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' or 'agent1'.")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1"
)

MODEL = "openai/gpt-oss-20b"

CATALOG = {
    "strawberry keychain": {
        "price": "Rs 150",
        "category": "Keychain",
        "colors": ["Red", "Pink", "Pastel Pink"],
        "customizable": True
    },
    "watermelon keychain": {
        "price": "Rs 150",
        "category": "Keychain",
        "colors": ["Red & Green", "Pastel"],
        "customizable": True
    },
    "mini crochet charm": {
        "price": "Rs 120",
        "category": "Charm / Mini Plushie",
        "colors": ["Pastel", "Yellow", "Lavender", "Custom"],
        "customizable": True
    },
    "floral hair accessory": {
        "price": "Rs 180",
        "category": "Hair Accessory",
        "colors": ["Pink", "White", "Sunflower Yellow", "Custom"],
        "customizable": True
    }
}

SYSTEM = f"""
ROLE:
You are a friendly and professional AI assistant
for Diya Creations, a handmade crochet shop.

FACTS:
Available crochet catalog:
{json.dumps(CATALOG)}

RULES:
1. Help customers explore available crochet items.
2. Explain item categories, prices, and yarn color options.
3. Recommend items based on customer budget, occasion, and preferences.
4. Help customers compare different crochet items.
5. Never invent prices, items, or making timelines.
6. If information is unavailable, ask the customer
   to confirm with Diya Creations.
7. Remember the customer's name and preferences
   during the conversation.

FORMAT:
Keep responses short, clear and friendly.
Respond in English or Telugu based on the customer.
"""


def log_call(func):
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        result = func(*args, **kwargs)
        print(f"[LOG] {func.__name__}{args} -> {result!r}")
        return result
    return wrapper


@log_call
def get_item_details(item_name: str) -> dict:
    """Return the available details of a crochet item at Diya Creations."""
    key = item_name.lower().strip()
    if key not in CATALOG:
        return {"error": f"{item_name} is not in our Diya Creations catalog."}
    return CATALOG[key]


@log_call
def get_item_price(item_name: str) -> str:
    """Return the listed price (in Rs) of a Diya Creations crochet item."""
    key = item_name.lower().strip()
    if key not in CATALOG:
        return f"{item_name} is not listed in our Diya Creations catalog."
    return CATALOG[key]["price"]


history = [
    {"role": "system", "content": SYSTEM}
]

MAX_TURNS = 8


def chat(user_text: str) -> str:
    history.append({
        "role": "user",
        "content": user_text
    })

    recent = [history[0]] + history[1:][-MAX_TURNS:]

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=recent,
            temperature=0.3
        )
        reply = response.choices[0].message.content

    except RateLimitError:
        reply = "We are currently busy. Please try again in a minute."

    except AuthenticationError:
        reply = "There is an API authentication problem. Please check the API key."

    except APIConnectionError:
        reply = "I cannot connect to the server right now. Please try again."

    history.append({
        "role": "assistant",
        "content": reply
    })

    return reply


if __name__ == "__main__":
    print("Diya Creations - Crochet Shop Assistant")
    print("Type 'exit' or 'bye' to stop.\n")

    while True:
        user_text = input("You: ")

        if user_text.lower().strip() in ("bye", "exit", "quit"):
            print("Assistant: Thank you for visiting Diya Creations!")
            break

        print("Assistant:", chat(user_text))
