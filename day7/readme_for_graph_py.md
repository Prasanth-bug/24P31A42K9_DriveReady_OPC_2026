# `graph.py` — LangGraph Workflow & Order Extraction Schema

## Overview
`graph.py` defines the AI extraction schema, state structure, and human-in-the-loop state machine for **Diya Creations** using LangGraph and Pydantic.

---

## Key Components

### 1. `CrochetOrder` (Pydantic Structured Output)
Forces the LLM (`extractor = llm.with_structured_output(CrochetOrder)`) to extract clean, validated fields from free-form customer messages:
* **`name`**: Customer's first name.
* **`item`**: Restricted via `Literal` to your catalog items (`"strawberry keychain"`, `"watermelon keychain"`, `"mini crochet charm"`, `"floral hair accessory"`).
* **`qty`**: Integer quantity ($\ge 1$).
* **`color`**: Requested yarn color (defaults to `"default"` if not mentioned).
* **`date`**: Pickup or delivery date as stated by the customer.
* **`notes`**: Extra customization details (such as pearl ends, gift tags, or stall pickup).

### 2. `CrochetShopState`
A `TypedDict` tracking data across graph steps:
* `message`: Raw customer text.
* `order`: Dictionary of extracted fields plus the calculated `total`.
* `approved`: Boolean set after owner review.
* `reply`: Final message sent back to the customer.

### 3. Graph Nodes & Flow
```text
START ──▶ sales ──▶ owner_approval ──┬── (yes) ──▶ operations ──▶ END
                                     └── (no)  ──▶ decline    ──▶ END
```
* **`sales`**: Extracts `CrochetOrder` from `message`, normalizes optional fields, and computes `total = CATALOG[parsed.item] * parsed.qty`.
* **`owner_approval`**: Calls LangGraph's `interrupt()` to pause execution and surface the draft order to `app.py`.
* **`operations`**: Runs only when approved (`yes`/`y`). Calls `save_order(o)` from `tools.py` and builds a confirmation message.
* **`decline`**: Runs when rejected (`no`/`n`). Returns a polite follow-up message without writing to the CSV.

### 4. Checkpointer
`graph = builder.compile(checkpointer=InMemorySaver())` enables pausing and resuming execution across `interrupt()` calls.