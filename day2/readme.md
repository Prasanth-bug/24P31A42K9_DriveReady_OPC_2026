# Day 2 - Task 2: Multi-Turn Diya Creations Crochet Assistant with Catalog & Tools

## Overview
Day 2 builds upon the **Diya Creations** crochet assistant by introducing **structured catalog modeling**, **function tools with logging decorators**, **multi-turn conversational memory with a sliding window**, and **production error handling**.

---

## Key Components (`task2.py`)

### 1. Diya Creations Product Catalog (`CATALOG`)
The handmade crochet inventory is represented as a structured Python dictionary matching Day 7 pricing:
- **Strawberry Keychain**: Rs 150 | Keychain | Red, Pink, Pastel Pink
- **Watermelon Keychain**: Rs 150 | Keychain | Red & Green, Pastel
- **Mini Crochet Charm**: Rs 120 | Charm / Mini Plushie | Pastel, Yellow, Lavender, Custom
- **Floral Hair Accessory**: Rs 180 | Hair Accessory | Pink, White, Sunflower Yellow, Custom

### 2. Four-Part System Prompt
- **ROLE**: Friendly and professional AI assistant for Diya Creations, a handmade crochet shop.
- **FACTS**: Injected directly from `json.dumps(CATALOG)`.
- **RULES**: Explore items, explain colors and prices, recommend gifts, compare products, never invent prices, confirm with Diya Creations when unsure, and remember customer name and preferences.
- **FORMAT**: Short, clear, friendly; English or Telugu matching the customer.

### 3. Tool Functions with `@log_call` Decorator
The `@log_call` decorator wraps functions using `functools.wraps` to inspect inputs and return values at runtime without altering core logic:
- `get_item_details(item_name: str) -> dict`: Returns the full catalog dictionary for an item.
- `get_item_price(item_name: str) -> str`: Returns the listed price in `Rs` for an item.

### 4. Sliding Context Window (`MAX_TURNS = 8`)
To maintain conversational continuity without overflowing model context or incurring excessive token costs:
```python
recent = [history[0]] + history[1:][-MAX_TURNS:]
```
This ensures the system prompt is always preserved while older turns roll off cleanly.

### 5. Defensive Error Handling (`try / except`)
Catches API exceptions gracefully and informs the customer politely instead of crashing:
- `RateLimitError`: Advises the customer that the system is busy and to retry shortly.
- `AuthenticationError`: Flags API key configuration issues.
- `APIConnectionError`: Handles network connectivity drops.

---

## File Structure
```
day2/
├── task2.py     # Multi-turn crochet shop assistant with catalog, tools, and error handling
└── readme.md    # Documentation and explanation of concepts
```

---

## Setup & Running

### 1. Prerequisites
```bash
pip install -q openai python-dotenv
```

### 2. API Key Configuration
Set `GROQ_API_KEY` in `.env` (or `agent1` in Google Colab Secrets / terminal env):
```bash
# Windows PowerShell
$env:GROQ_API_KEY = "your_groq_api_key_here"

# Linux / macOS
export GROQ_API_KEY="your_groq_api_key_here"
```

### 3. Run the Chatbot
```bash
python task2.py
```

---

## Sample Conversation Output

```text
Diya Creations - Crochet Shop Assistant
Type 'exit' or 'bye' to stop.

You: Hi, my name is Priya. What crochet items do you have under Rs 160?
Assistant: Hello Priya! Under Rs 160, we have the Mini Crochet Charm (Rs 120), Strawberry Keychain (Rs 150), and Watermelon Keychain (Rs 150). Would you like to explore colors for any of these?

You: Tell me about the mini crochet charm.
Assistant: The Mini Crochet Charm is priced at Rs 120 and can be customized in Pastel, Yellow, Lavender, or your choice of yarn color!

You: Floral hair accessory price entha?
Assistant: ఫ్లోరల్ హెయిర్ యాక్సెసరీ ధర Rs 180. ఇది పింక్, వైట్, సన్‌ఫ్లవర్ ఎల్లో మరియు కస్టమ్ కలర్స్‌లో లభిస్తుంది.

You: exit
Assistant: Thank you for visiting Diya Creations!
```
