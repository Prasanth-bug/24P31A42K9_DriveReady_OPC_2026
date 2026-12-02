# Day 8 · An AI Workforce with a Supervisor (Diya Creations)

## Overview
Day 8 completes **Level 3 (Multi-Agent Systems)** by building the full **Diya Creations** AI workforce managed by a **supervisor**:
- **Marketing**: Drafts warm Instagram posts and festival offers for the owner to review.
- **Sales & Support**: Answers customer FAQs, checks prices/stall hours, and extracts complete crochet orders.
- **Operations**: Saves owner-approved orders to `data/orders.csv` and generates a formatted invoice.
- **Supervisor + Safety Nets**: Uses hard code rules first and structured LLM judgement second, enforces `owner_approval` via `interrupt()`, stops runaway loops with `recursion_limit: 15`, and records every step in `team.log`.

---

## 1. Design from the Owner's Problems

| Owner's Problem | Group | Role |
| :--- | :--- | :--- |
| "I never have time to post festival offers or new crochet drops" | Bringing customers in | **Marketing** |
| "Customers keep asking prices, colors, care rules, and stall timings" | Talking to customers | **Sales & Support** |
| "Crochet order details and custom notes get lost in chat" | Talking to customers | **Sales & Support** |
| "I write invoices and update my order register late at night" | Recording & delivering | **Operations** |

---

## 2. Role Cards

| | Marketing | Sales & Support | Operations |
| :--- | :--- | :--- | :--- |
| **Job** | Draft social posts and offers for the owner | Answer customers; collect complete crochet orders | Save approved orders; generate invoices |
| **Tools** | None (writing only) | `get_price`, `is_open`, `search_faq` | `save_order` |
| **Reads** | `message` | `message` | `order` |
| **Writes** | `post`, `reply`, `done` | `reply`, `order`, `done` | `invoice`, `reply`, `done` |
| **Needs Approval?** | Yes, owner reviews draft before posting | Only for custom discounts | Yes, always routed through `owner_approval` (`interrupt()`) |
| **Never** | Invent prices or offers not given by owner | Promise custom rush slots; write directly to CSV | Modify `order` or talk about unrelated topics |

---

## 3. Shared-State Contract (`TeamState`)

Every important key has **one writer** and clear readers:

| Key | Written By | Read By | Purpose |
| :--- | :--- | :--- | :--- |
| `message` | CLI loop (`task8.py`) | `supervisor`, `sales`, `marketing` | Incoming customer or `Owner:` message |
| `reply` | Each worker (`sales`, `marketing`, `operations`, `decline`) | CLI loop (`task8.py`) | Final response printed to the user |
| `order` | `sales` **ONLY** | `owner_approval`, `operations` | Validated `CrochetOrder` dict + `total` (`Rs`) |
| `approved` | `owner_approval` **ONLY** | `supervisor`, `after_approval` | Boolean owner decision (`yes` / `no`) |
| `invoice` | `operations` **ONLY** | CLI loop (`task8.py`) | Formatted `INVOICE · Diya Creations` receipt |
| `post` | `marketing` **ONLY** | Owner (via `reply`) | Draft Instagram/promotion text |
| `done` | Appended by each worker | `supervisor` | Tracks which agents already acted |
| `next` | `supervisor` **ONLY** | `route` conditional edge | Next node: `marketing`, `sales`, `operations`, or `FINISH` |

---

## 4. File Structure & Code Sections (`task8.py`)

```
day8/
├── task8.py    # Complete Day 8 supervisor team (Tools, Agents, StateGraph, CLI & Logging)
└── README.md   # Role cards, shared-state contract, architecture, and sign-off tests
```

Inside `task8.py`, sections are organized cleanly from bottom to top:
1. **Setup & Logging**: `team.log` + console handler, `.env` / Colab secret loading, `ChatGroq`.
2. **Catalog, Hours, ChromaDB & CSV**: `CATALOG`, `HOURS`, 12 `FAQS`, `chromadb.PersistentClient("data/chroma")`, and `save_order`.
3. **Scoped Agent Tools**: `get_price`, `is_open`, `search_faq`.
4. **Workers & Approval Gate**: `CrochetOrder`, `OrderCheck`, `sales`, `marketing`, `owner_approval`, `operations`, `decline`.
5. **Supervisor & Graph**: `TeamState`, `Decision`, `supervisor`, `StateGraph`, `InMemorySaver`.
6. **Interactive CLI**: `recursion_limit: 15`, `GraphRecursionError` guard, and `Command(resume=...)`.

---

## 5. Supervisor, Recursion Limit & Logging

- **Code Rules First, Model Second**:
  1. `"approved" in state` → `FINISH` (`order handled`)
  2. `"marketing" in done` → `FINISH` (`post drafted`)
  3. `"sales" in done and not state.get("order")` → `FINISH` (`customer answered`)
  4. Otherwise `decider` (`llm.with_structured_output(Decision)`) picks from `Literal["marketing", "sales", "operations", "FINISH"]` with a short `reason`.
- **Owner Gate**: Selecting `"operations"` in `supervisor` always routes to `"owner_approval"` before `"operations"` or `"decline"`.
- **Recursion Limit**: Top-level config key `{"configurable": {"thread_id": ...}, "recursion_limit": 15}` catches runaway loops via `GraphRecursionError`.
- **Black-Box Logging**: `logging` writes timestamped decisions and reasons to `team.log` and stdout (never logging API keys or sensitive customer data).

---

## 6. Setup & Running

### 1. Install Dependencies
```bash
pip install -qU langchain langchain-groq langgraph chromadb python-dotenv pydantic
```

### 2. Configure `.env`
Ensure `GROQ_API_KEY` is set in `.env` (or in your terminal environment).

### 3. Run the Team
```bash
cd day8
python task8.py
```

---

## 7. Multi-Agent Sign-Off Tests

Run these 5 checks in `python task8.py`:

1. **FAQ only**
   > `Do you deliver and how should I wash a crochet keychain?`
   - Expected: `supervisor` → `sales` → `FINISH`. No owner approval asked.
2. **Complete Order → Owner Says `yes`**
   > `I'm Ananya, 2 strawberry keychains in pink for Saturday, gift wrap please.`
   - Expected: `sales` → `owner_approval` → type `yes` → `operations` → `INVOICE · Diya Creations` (`Rs 300`), and a new row appears in `data/orders.csv`.
3. **Complete Order → Owner Says `no`**
   > `I'm Rohit, 4 watermelon keychains for Friday.`
   - Expected: `sales` → `owner_approval` → type `no` → `decline` message; `data/orders.csv` is unchanged.
4. **Owner Marketing Request**
   > `Owner: write an Instagram post for our handmade strawberry keychains and floral hair accessories.`
   - Expected: `supervisor` → `marketing` → draft post under 40 words → `FINISH`.
5. **Check `team.log`**
   - Open `team.log` and verify every supervisor decision, reason, owner decision, and invoice total is recorded.
