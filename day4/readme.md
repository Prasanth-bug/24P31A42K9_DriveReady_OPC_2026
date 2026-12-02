# Day 4 · Tools, Structured Output, and Google Sheets

## Overview
Day 4 transforms the **Diya Creations** assistant from a pure text generator into an **action-capable agent equipped with tools ("hands")**:
- **Live Lookups**: Queries crochet item categories, yarn color options, and unit prices (`Rs`).
- **Data Validation with Pydantic**: Translates unstructured, messy customer messages into strictly typed `CrochetOrderEnquiry` objects matching Day 7's order schema.
- **External Persistence**: Logs confirmed customer enquiries into a live Google Sheet (`"Diya Creations Enquiries"`) using `gspread`.
- **Error Resilience**: Manages rate limits (HTTP 429), retries, and defensive tool error handling.

---

## Conceptual Deep Dive & Core Topics

### 1. Why Agents Need Tools (Hands for the Brain)
- **The LLM Limitation**: A language model alone only generates text from prompt context. It cannot check real-time catalog values, compute reliable totals, or persist enquiries.
- **The Solution**: Tools are standard Python functions that the model can request. The model decides **when** to call a tool and **what arguments** to pass, while your Python runtime executes the function safely.

### 2. How Function Calling Works (The Waiter & The Kitchen Analogy)
> **The Model Never Runs Your Code!**
- **Customer**: The user asking a question or placing a crochet enquiry.
- **Waiter (LLM)**: Decides which tool is needed and creates a tool call request.
- **Kitchen (Python Runtime)**: Runs the Python function (`get_item_price`, `log_enquiry`, etc.).
- **Plate (Tool Message)**: Sends the tool output back to the model to summarize for the customer.

```
┌────────────────┐                     ┌────────────────────┐
│ User Message   │ ──────────────────> │ Model              │
└────────────────┘                     │ Decides to call    │
                                       │ get_item_price()   │
                                       └─────────┬──────────┘
                                                 │ Tool Call Request
                                                 ▼
┌────────────────┐                     ┌────────────────────┐
│ Final Response │ <────────────────── │ Python Environment │
│ to User        │  Model summarizes   │ Executes function  │
└────────────────┘  the tool result    │ & returns result   │
                                       └────────────────────┘
```

### 3. Writing Good Tools with `@tool`
| Rule | Why It Matters | Example |
| :--- | :--- | :--- |
| **`snake_case` Name** | Clear identifier for the model. | `get_item_price` vs `tool_1` |
| **Strict Type Hints** | Generates JSON Schema parameter validation rules. | `item_name: str`, `qty: int` |
| **Detailed Docstring** | Tells the model what the tool does and when to call it. | `"Get the listed unit price (in Rs) of a Diya Creations crochet item."` |
| **Defensive Returns** | Return helpful messages rather than raising uncaught exceptions. | Return `"Item not available. Available: ..."` instead of `KeyError` |

### 4. Structured Output with Pydantic (`CrochetOrderEnquiry`)
```python
class CrochetOrderEnquiry(BaseModel):
    name: str = Field(description="Customer's first name")
    item: Literal[
        "strawberry keychain",
        "watermelon keychain",
        "mini crochet charm",
        "floral hair accessory"
    ]
    qty: int = Field(ge=1)
    color: Optional[str] = Field(default="default")
    date: str
    notes: Optional[str] = Field(default="")
```
- Notice how this schema directly prepares for Day 7's `CrochetOrder` model!
- `llm.with_structured_output(CrochetOrderEnquiry)` guarantees type-safe extraction from messy chat messages.

### 5. Saving to Google Sheets (`gspread`)
- Opens or creates `"Diya Creations Enquiries"` with columns:
  `name | item | qty | color | date | notes | total`
- `log_enquiry` validates inputs through `CrochetOrderEnquiry`, computes `total = CATALOG[item]["price"] * qty`, and appends the row only after explicit customer confirmation.
- Includes a graceful local preview fallback if Google credentials are not configured locally.

---

## Implementation Architecture (`task4.py`)

### 1. Diya Creations Catalog (`CATALOG`)
```python
CATALOG = {
    "strawberry keychain": {"price": 150, "category": "Keychain", "colors": ["Red", "Pink", "Pastel Pink"], "customizable": True},
    "watermelon keychain": {"price": 150, "category": "Keychain", "colors": ["Red & Green", "Pastel"], "customizable": True},
    "mini crochet charm": {"price": 120, "category": "Charm / Mini Plushie", "colors": ["Pastel", "Yellow", "Lavender", "Custom"], "customizable": True},
    "floral hair accessory": {"price": 180, "category": "Hair Accessory", "colors": ["Pink", "White", "Sunflower Yellow", "Custom"], "customizable": True},
}
```

### 2. Agent Tools
1. **`get_item_details(item_name: str)`**: Returns category, unit price, color options, and customizability from `CATALOG`.
2. **`get_item_price(item_name: str)`**: Returns the official unit price in `Rs`.
3. **`log_enquiry(name, item, qty, date, color, notes)`**: Validates via `CrochetOrderEnquiry`, calculates `total`, and appends to Google Sheets (`ws.append_row`).

### 3. 14 System Prompt Guidelines
Enforces tool usage for prices and details, prohibits inventing prices/timelines, collects all required order fields (`name`, `item`, `qty`, `color`, `date`, optional `notes`), requires customer confirmation before `log_enquiry`, and supports English and Telugu.

---

## File Structure
```
day4/
├── task4.py     # Complete Day 4 code (Tools, Agent, Google Sheets, Pydantic Structured Output)
└── readme.md    # Conceptual guide and architecture for Diya Creations
```

---

## Setup & Running

### 1. Install Dependencies
```bash
pip install -qU langchain langchain-groq gspread python-dotenv
```

### 2. Configure API Key
Set `GROQ_API_KEY` in `.env` (or `agent1` in Google Colab Secrets).

### 3. Run the Script
```bash
python task4.py
```

---

## Sample Execution & Test Scenarios

### Scenario 1: Interactive Chat with Tool Invocations & Sheet Logging
```text
You: Hi, what is the price and color options for the strawberry keychain?
Assistant: The Strawberry Keychain is Rs 150 and is available in Red, Pink, and Pastel Pink.

You: I'm Ananya, I want 2 in pastel pink by Saturday with gift wrap.
Assistant: Thanks Ananya! Here is your enquiry summary:
- Name: Ananya
- Item: strawberry keychain
- Quantity: 2 (Total: Rs 300)
- Color: pastel pink
- Date: Saturday
- Notes: gift wrap

Would you like me to save this enquiry for Diya Creations?

You: Yes, please save it.
Assistant: Enquiry successfully saved for Ananya: 2 x strawberry keychain (pastel pink) for Saturday — Rs 300.
```

### Scenario 2: Batch Structured Output Extraction
```text
TEST 1
{'name': 'Ananya', 'item': 'strawberry keychain', 'qty': 2, 'color': 'pastel pink', 'date': 'Saturday', 'notes': 'gift wrap'}

TEST 2
{'name': 'Karthik', 'item': 'mini crochet charm', 'qty': 3, 'color': 'yellow and lavender', 'date': 'Friday', 'notes': 'college stall pickup'}
```
