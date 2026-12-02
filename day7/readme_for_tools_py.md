# `tools.py` — LLM Configuration, Product Catalog & CSV Storage

## Overview
`tools.py` holds the shared resources used by `graph.py`: the Groq LLM client, the **Diya Creations** product price list (`CATALOG`), and the CSV persistence helper (`save_order`).

---

## Key Components

### 1. Environment & LLM Setup
```python
load_dotenv()
llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0.2, max_retries=3)
```
* Loads `GROQ_API_KEY` from your local `.env` file.
* Initializes `ChatGroq` with low temperature (`0.2`) for consistent, reliable order extraction.

### 2. `CATALOG` (Product Menu & Pricing)
```python
CATALOG = {
    "strawberry keychain": 150,
    "watermelon keychain": 150,
    "mini crochet charm": 120,
    "floral hair accessory": 180,
}
```
* Maps each crochet item name (in `Rs`) to its unit price.
* **Important:** Whenever you add, rename, or remove an item in `CATALOG`, update the matching `Literal[...]` list in `CrochetOrder` inside `graph.py` so the extractor recognizes it.

### 3. `save_order(order, path="data/orders.csv")`
* Automatically creates the `data/` folder if it does not exist yet.
* Writes the CSV header row (`name,item,qty,color,date,notes,total`) the first time `data/orders.csv` is created.
* Appends each owner-approved order as a new row without overwriting previous orders.