# Install dependencies if needed: pip install -qU langchain langchain-groq python-dotenv

import os
import csv
import json
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.output_parsers import StrOutputParser

load_dotenv()

# ==================================================
# 1. YOUR BUSINESS: DIYA CREATIONS CROCHET SHOP
# ==================================================

try:
    from google.colab import userdata
    api_key = userdata.get("agent1") or userdata.get("GROQ_API_KEY")
except ImportError:
    api_key = os.getenv("GROQ_API_KEY") or os.getenv("agent1")

if not api_key:
    raise ValueError("Groq API key not found. Set 'GROQ_API_KEY' or 'agent1'.")

os.environ["GROQ_API_KEY"] = api_key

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

SYSTEM = """
ROLE:
You are a friendly and professional AI assistant
for Diya Creations, a handmade crochet shop.

FACTS:
Available crochet catalog: {shop_catalog}

RULES:
1. Help customers explore available handmade crochet items.
2. Explain prices (in Rs), categories, and yarn color options.
3. Recommend items based on customer budget and occasion.
4. Compare available crochet items.
5. Never invent prices, items, or yarn colors not listed.
6. If an item is unavailable, ask the customer to
   confirm with Diya Creations.
7. Remember the customer's name and preferences.
8. Respond in English or Telugu based on the customer.

{extra_rule}

FORMAT:
Keep responses short, clear and friendly.
"""

# ==================================================
# 2. CREATE LANGCHAIN CHAIN
# ==================================================


def create_chain(temperature, extra_rule=""):
    llm = ChatGroq(
        model=MODEL,
        temperature=temperature
    )

    prompt = ChatPromptTemplate.from_messages([
        ("system", SYSTEM),
        MessagesPlaceholder("history"),
        ("human", "{question}")
    ])

    prompt = prompt.partial(
        shop_catalog=json.dumps(CATALOG),
        extra_rule=extra_rule
    )

    return prompt | llm | StrOutputParser()


# ==================================================
# 3. YOUR TESTS: CREATE tests.csv
# ==================================================

TEST_CASES = [
    ["What is the price of a strawberry keychain?", "150"],
    ["Tell me about the watermelon keychain.", "watermelon"],
    ["Which crochet item costs Rs 120?", "charm"],
    ["What is the price of the floral hair accessory?", "180"],
    ["Which items are keychains?", "strawberry"],
    ["Can I customize the yarn color of a mini crochet charm?", "custom"],
    ["Which item is a hair accessory?", "floral"],
    ["Do you sell crochet tote bags?", "diya creations"],
    ["What colors are available for the floral hair accessory?", "sunflower"],
    ["Which is the most affordable item in your catalog?", "120"]
]

with open("tests.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow(["question", "must_include"])
    writer.writerows(TEST_CASES)

print("tests.csv created successfully.")

# ==================================================
# 4. RUN TESTS AND CALCULATE PASS RATE
# ==================================================


def run_tests(chain):
    passed = 0
    total = 0

    with open("tests.csv", "r", encoding="utf-8") as file:
        tests = csv.DictReader(file)

        for test in tests:
            total += 1

            try:
                answer = chain.invoke({
                    "history": [],
                    "question": test["question"]
                })

                expected = test["must_include"].lower()
                success = expected in answer.lower()

                if success:
                    passed += 1

                print(
                    "PASS" if success else "FAIL",
                    "|", test["question"],
                    "->", answer[:100]
                )

            except Exception as error:
                print("ERROR:", error)

    rate = (passed / total) * 100 if total else 0

    print(f"\nPass rate: {passed}/{total} = {rate:.0f}%")

    return rate


if __name__ == "__main__":
    # ==================================================
    # 5. BASELINE TEST
    # ==================================================

    print("\n========== BASELINE TEST ==========")

    chain = create_chain(0.2)
    baseline_rate = run_tests(chain)

    # ==================================================
    # 6. IMPROVE: CHANGE ONE PROMPT RULE
    # ==================================================

    print("\n========== IMPROVED PROMPT TEST ==========")

    IMPROVEMENT = """
    IMPORTANT:
    When a requested crochet item is not in the catalog,
    clearly include the exact phrase
    'confirm with Diya Creations'.
    """

    improved_chain = create_chain(
        temperature=0.2,
        extra_rule=IMPROVEMENT
    )

    improved_rate = run_tests(improved_chain)

    print("\n========== IMPROVEMENT COMPARISON ==========")
    print("Before improvement:", baseline_rate, "%")
    print("After improvement:", improved_rate, "%")

    if improved_rate > baseline_rate:
        print("Result: Pass rate increased.")
    elif improved_rate < baseline_rate:
        print("Result: Pass rate decreased.")
    else:
        print("Result: Pass rate remained the same.")

    # ==================================================
    # 7. SWITCH: TEMPERATURE = 1.0
    # RUN TESTS TWICE
    # ==================================================

    print("\n========== TEMPERATURE 1.0 - RUN 1 ==========")

    creative_chain = create_chain(
        temperature=1.0,
        extra_rule=IMPROVEMENT
    )

    temperature_run1 = run_tests(creative_chain)

    print("\n========== TEMPERATURE 1.0 - RUN 2 ==========")

    temperature_run2 = run_tests(creative_chain)

    print("\n========== TEMPERATURE COMPARISON ==========")
    print("Run 1:", temperature_run1, "%")
    print("Run 2:", temperature_run2, "%")

    # ==================================================
    # 8. AGENT OR NOT?
    # CLASSIFY THREE DIYA CREATIONS JOBS
    # ==================================================

    JOBS = {
        "Calculate the total price of 3 strawberry keychains (3 * 150)":
            "Plain code",

        "Describe the colors and price of the floral hair accessory":
            "One LLM call",

        "Understand gift requirements, look up multiple crochet items, check custom color options, and log an order":
            "Agent"
    }

    print("\n========== AGENT OR NOT? ==========")

    for job, category in JOBS.items():
        print(job, "->", category)

    # ==================================================
    # 9. INTERACTIVE DIYA CREATIONS CHAT
    # ==================================================

    print("\n========== DIYA CREATIONS ASSISTANT ==========")

    history = []
    chat_chain = create_chain(temperature=0.2, extra_rule=IMPROVEMENT)

    while True:
        user_text = input("\nYou: ")

        if user_text.lower().strip() in ("exit", "bye", "quit"):
            print("Assistant: Thank you for visiting Diya Creations!")
            break

        try:
            answer = chat_chain.invoke({
                "history": history,
                "question": user_text
            })

            history.extend([
                ("human", user_text),
                ("ai", answer)
            ])

            print("Assistant:", answer)

        except Exception as error:
            print("Error:", error)
