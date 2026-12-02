# Install dependency if needed: pip install -q openai python-dotenv

import os
from dotenv import load_dotenv
from openai import OpenAI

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

SYSTEM_PROMPT = """
You are an AI Crochet Shop Assistant for Diya Creations.

Your responsibility is to help customers explore handmade crochet items,
understand yarn options and customization possibilities, compare products,
and pick items that fit their gifting or personal needs.

You represent Diya Creations, a handmade crochet studio and stall.

Guidelines:
1. Greet customers warmly and politely.
2. Answer questions about available crochet items (keychains, charms, and hair accessories).
3. Explain product details, yarn color variations, and customization options clearly.
4. Help customers compare different handmade items.
5. Recommend crochet items based on customer occasion, budget, and preferences.
6. Keep explanations simple, friendly, and easy to follow.
7. Never invent prices, stock counts, or delivery promises.
8. If any detail is unavailable, politely advise confirming with Diya Creations.
9. Ask clarifying questions whenever item, color, quantity, or needed-by date is unclear.
10. Maintain a warm, artisan-friendly, and professional tone.
"""

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": "Hi! I am looking for cute handmade crochet gift ideas for my friend."
        }
    ],
    temperature=0.2
)

print(response.choices[0].message.content)
print("\nToken Usage:", response.usage)
