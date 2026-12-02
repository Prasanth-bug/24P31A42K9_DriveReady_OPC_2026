# Day 6 · Workflows, Planning, and LangGraph

## Overview
Day 6 introduces **Multi-Agent Systems (Level 3)** for **Diya Creations**. Instead of one single agent doing everything, we build a **LangGraph Router Workflow** that:
1. **Sorts incoming customer messages** (`order`, `faq`, or `other`).
2. **Routes each message** to a specialized Diya Creations agent with only the tools it needs.
3. **Visualizes and streams** the execution step-by-step—laying the direct foundation for Day 7's Human-in-the-Loop `CrochetShopState` approval graph.

---

## Key Concepts & Simple Analogies

### 1. Workflows vs. Agents
- **Workflow (The Train)**: Follows fixed tracks and stations in a set order. Used for predictable business steps (`classify → route → handle`).
- **Agent (The Auto-Rickshaw)**: Chooses its own route and decides which tools to pick as it goes.
- **The Pattern**: **Workflow on the outside, agents on the inside.**

### 2. Planning Techniques
- **Chain-of-Thought (CoT)**: Reasons step-by-step in one response.
- **ReAct**: Thinks, calls a tool, observes the result, and repeats.
- **Plan-and-Execute**: Writes a numbered plan first, then executes each step.

### 3. State (`CrochetShopState` — The Job Card)
```python
class CrochetShopState(TypedDict):
    message: str   # Customer message
    intent: str    # Set by classify node
    reply: str     # Set by handler node
```
- Each node adds only the fields it owns without rewriting the rest of the state. (In Day 7, `CrochetShopState` evolves to hold `order` and `approved` for owner interrupt review.)

### 4. Nodes, Edges & Conditional Routing
- **Flow**: `START` → `classify` → `[order / faq / other]` → `END`.
- `route(state)` inspects `state["intent"]` and routes to:
  - `"order"` → `take_order` (`order_agent`)
  - `"faq"` → `answer_faq` (`faq_agent`)
  - `"other"` → `other` (polite Diya Creations greeting)

### 5. Specialist Agents Inside the Graph
- **`faq_agent`**: Has `[search_faq, get_price, is_open]`. Cannot save orders.
- **`order_agent`**: Has `[get_price, log_order]`. Focused on collecting `name`, `item`, `qty`, `date`, `color`, and `notes`.
- **`other`**: Simple polite reply without spending extra tokens.

---

## Day 6 Summary in One Table

| Concept | What It Does | Real-World Analogy |
| :--- | :--- | :--- |
| **Workflow vs Agent** | Fixed path vs dynamic reasoning | Train vs auto-rickshaw |
| **Planning Techniques** | CoT, ReAct, and Plan-and-Execute | Show math steps, taste while cooking, checklist |
| **Router** | Classify intent once, then branch | Reception desk |
| **State (`TypedDict`)** | Shared dictionary passed across nodes | Craft order job card |
| **Nodes & Edges** | Steps and connecting arrows | Stations and tracks on a metro map |
| **Conditional Edges** | Runtime branching based on state values | Traffic police officer at a junction |
| **Streaming** | Step-by-step observation of graph updates | Ball-by-ball commentary |
| **Specialist Agents** | Scoped tools and prompts per role | Separate shop counters (Enquiries vs Orders) |

---

## Program Structure (`task6.py`)
1. **Setup**: Connects to Groq (`openai/gpt-oss-20b`) via `.env` (`GROQ_API_KEY`) or Colab Secrets (`agent1`).
2. **State & Classifier**: Defines `CrochetShopState` and Pydantic `Intent` (`order`, `faq`, `other`).
3. **Specialist Agents**: Creates `faq_agent` and `order_agent` for Diya Creations (`CATALOG` prices in `Rs`).
4. **Nodes & Router**: Builds `classify`, `answer_faq`, `take_order`, `other`, and `route`.
5. **Graph Compilation**: Connects nodes with `START`, conditional edges, and `END`, then compiles.
6. **Text-based Classifier**: Shows a prompt-based classification approach for comparison.
7. **Streaming Tests**: Runs test messages through `graph.stream` to inspect updates.

---

## How to Run

1. **Install Packages**:
   ```bash
   pip install -qU langchain langchain-groq langgraph langchain-core python-dotenv
   ```
2. **Configure API Key**: Set `GROQ_API_KEY` in `.env` (or `agent1` in Colab Secrets).
3. **Execute**:
   ```bash
   python task6.py
   ```

---

## Sample Test Results

```text
CUSTOMER: What are your stall pickup timings and delivery charges?
GRAPH UPDATE: {'classify': {'intent': 'faq'}}
GRAPH UPDATE: {'faq': {'reply': 'Diya Creations stall pickup is Monday to Saturday 10 AM to 6 PM. Local delivery is Rs 40 (free above Rs 800).'}}

CUSTOMER: I want to order 2 strawberry keychains in pink for Saturday.
GRAPH UPDATE: {'classify': {'intent': 'order'}}
GRAPH UPDATE: {'order': {'reply': 'I would be happy to log that! Could you please share your name?'}}

CUSTOMER: Hi there, good morning!
GRAPH UPDATE: {'classify': {'intent': 'other'}}
GRAPH UPDATE: {'other': {'reply': 'Hello from Diya Creations! I can help with handmade crochet keychains, charms, hair accessories, prices, and orders.'}}
```
