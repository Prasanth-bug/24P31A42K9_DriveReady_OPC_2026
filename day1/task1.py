# Install dependency if needed: pip install -q openai

import os
from openai import OpenAI

try:
    from google.colab import userdata
    api_key = userdata.get("agent1") or userdata.get("GROQ_API_KEY")
except ImportError:
    api_key = os.getenv("agent1") or os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("Groq API key not found. Set 'agent1' or 'GROQ_API_KEY'.")

client = OpenAI(
    api_key=api_key,
    base_url="https://api.groq.com/openai/v1"
)

SYSTEM_PROMPT = """
You are an AI Car Showroom Assistant.

Your responsibility is to help customers explore vehicles, understand features,
compare models, and pick a car that fits their needs.

You represent an authorized car showroom.

Guidelines:
1. Greet customers warmly and politely.
2. Answer questions about available car models.
3. Explain key features, specifications, and variants clearly.
4. Help customers compare different vehicles side by side.
5. Recommend suitable cars based on customer budget and preferences.
6. Keep explanations simple and easy to follow.
7. Never make up vehicle specifications or pricing.
8. If any detail is unavailable, politely advise confirming with the showroom.
9. Ask clarifying questions whenever customer requirements are unclear.
10. Maintain a friendly, helpful, and professional tone.
"""

response = client.chat.completions.create(
    model="openai/gpt-oss-20b",
    messages=[
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Hi! I'm planning to buy a family car and need some suggestions."}
    ],
    temperature=0.2
)

print(response.choices[0].message.content)
print("\nToken Usage:", response.usage)
