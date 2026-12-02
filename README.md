# 24P31A42K9 - DriveReady OPC 2026: Agentic AI (Diya Creations)

Welcome to the **DriveReady OPC 2026** repository for **Agentic AI**.

This repository builds a complete, progressive 8-day Agentic AI project for **Diya Creations**, a handmade crochet studio and stall offering:
- **Strawberry Keychain** (`Rs 150`)
- **Watermelon Keychain** (`Rs 150`)
- **Mini Crochet Charm** (`Rs 120`)
- **Floral Hair Accessory** (`Rs 180`)

---

## Repository Structure

```
24P31A42K9_DriveReady_OPC_2026/
├── day1/
│   ├── task1.py                 # Diya Creations Crochet Shop Assistant using OpenAI SDK on Groq
│   └── README.md                # Day 1 task description, guidelines, and execution details
├── day2/
│   ├── task2.py                 # Multi-turn Diya Creations Chatbot with catalog, tools, memory & error handling
│   └── readme.md                # Day 2 documentation, concepts, and execution guide
├── day3/
│   ├── task3.py                 # LangChain Diya Creations Assistant with LCEL, memory & evaluation suite
│   └── readme.md                # Day 3 documentation, Agent vs Chatbot, and LangChain concepts
├── day4/
│   ├── task4.py                 # Tools, Pydantic Structured Output (CrochetOrderEnquiry) & Google Sheets
│   └── readme.md                # Day 4 documentation on function calling, Pydantic, and gspread
├── day5/
│   ├── task5.py                 # RAG with ChromaDB, LangGraph Multi-Tenant Memory & Evaluation Suite
│   └── readme.md                # Day 5 documentation on vector search, checkpointers, and safety fallbacks
├── day6/
│   ├── task6.py                 # Multi-Agent Router Workflow with LangGraph, Specialist Agents & Streaming
│   └── readme.md                # Day 6 documentation on workflows, planning, state, and conditional edges
├── day7/
│   ├── app.py                   # Customer CLI & Owner Human-in-the-Loop approval loop
│   ├── graph.py                 # LangGraph workflow with CrochetOrder extraction & interrupt()
│   ├── tools.py                 # ChatGroq LLM config, CATALOG prices (Rs), and CSV order persistence
│   ├── requirements.txt         # Day 7 Python dependencies
│   ├── readme_for_app_py.md     # Documentation for app.py
│   ├── readme_for_graph_py.md   # Documentation for graph.py
│   └── readme_for_tools_py.md   # Documentation for tools.py
├── day8/
│   ├── task8.py                 # Supervisor multi-agent team (Tools, Agents, StateGraph, CLI & Logging)
│   └── README.md                # Role cards, shared-state contract, architecture & sign-off tests
├── .env.example                 # Template for environment configuration
├── .gitignore                   # Standard Python gitignore
└── README.md                    # Repository overview
```

---

## Modules Overview

### [Day 1 - Task 1: Diya Creations Crochet Shop Assistant](./day1)
- Initializing the OpenAI SDK connected to Groq (`openai/gpt-oss-20b`).
- System prompt engineering implementing a 10-point guideline for handmade crochet shop interactions.
- Customer gift inquiry execution with token usage tracking.

### [Day 2 - Task 2: Multi-Turn Crochet Assistant with Catalog & Tools](./day2)
- Structured data modeling of the Diya Creations product catalog (`CATALOG` with Rs pricing and yarn colors).
- Four-part system prompt (Role, Facts, Rules, Format) with English and Telugu multilingual support.
- Function tools (`get_item_details`, `get_item_price`) wrapped with `@log_call` decorator for runtime tracing.
- Multi-turn conversation management with a sliding window buffer (`MAX_TURNS = 8`).
- Exception handling (`RateLimitError`, `AuthenticationError`, `APIConnectionError`).

### [Day 3 - Task 3: Your First Agent & LangChain](./day3)
- Foundations of Agentic AI: Chatbot vs. Agent, Plain code vs. One LLM call vs. Agent classification.
- Rebuilding the Diya Creations assistant using **LangChain** and LCEL (`prompt | llm | StrOutputParser()`).
- Conversational memory management with `MessagesPlaceholder("history")`.
- Automated testing and regression evaluation suite (`tests.csv`, `run_tests`) with prompt-improvement and temperature sensitivity comparisons.

### [Day 4 - Task 4: Tools, Structured Output & Google Sheets](./day4)
- Agent tools via `@tool`: `get_item_details`, `get_item_price`, and `log_enquiry`.
- Strict schema validation with **Pydantic** (`CrochetOrderEnquiry`, `Literal` product constraints, `qty`, `color`, `date`, `notes`).
- Real-time persistence by appending confirmed customer enquiries to **Google Sheets** (`"Diya Creations Enquiries"`) via `gspread`, with local preview fallback.
- Direct structured output extraction with `llm.with_structured_output(CrochetOrderEnquiry)` over messy customer messages.

### [Day 5 - Task 5: RAG with ChromaDB & Multi-Tenant Memory](./day5)
- Semantic knowledge retrieval with **ChromaDB** (`diya_creations_faq`) holding 16 handmade crochet shop policies (making time, custom colors, bulk orders, stall pickup, delivery, washing care, gift wrapping, owner approval, etc.).
- Custom `@tool` `search_shop_faq` for context-grounded policy answers.
- Multi-tenant state isolation using **LangGraph** `InMemorySaver` and `thread_id` session routing.
- Automated 5-question policy regression test suite verifying factual answers and safe fallback compliance.

### [Day 6 - Task 6: Workflows, Planning & LangGraph](./day6)
- Transitions from single-agent handling to Level 3 multi-agent workflow routing.
- Deterministic workflow router built with **LangGraph** (`StateGraph`, `START`, `END`, conditional branching).
- Shared `CrochetShopState` schema (`TypedDict`) traveling across nodes.
- Separation of concerns: dedicated `faq_agent` and `order_agent` with scoped tools.
- Observability with step-by-step update streaming (`graph.stream`) and Mermaid diagrams.

### [Day 7 - Capstone: Human-in-the-Loop Order Agent](./day7)
- Production modular layout (`app.py`, `graph.py`, `tools.py`) for **Diya Creations**.
- Structured extraction (`CrochetOrder`) with automatic total calculation (`CATALOG[item] * qty` in `Rs`).
- Human-in-the-loop owner review using LangGraph `interrupt()` and `Command(resume=answer)` with per-order `InMemorySaver` threads.
- Approved orders persisted to `data/orders.csv`.

### [Day 8 - Multi-Agent Workforce with a Supervisor](./day8)
- Full **Diya Creations** AI team in [task8.py](./day8/task8.py): **Marketing** (owner social posts), **Sales & Support** (RAG FAQs, pricing, order extraction), and **Operations** (CSV persistence & formatted invoices).
- Role cards and explicit `TeamState` shared-state contract (`tools → agents → supervisor & graph → CLI`).
- Supervisor routing using deterministic code rules first and structured `Decision` judgement second, with mandatory `owner_approval` gate before `operations`.
- Runaway loop protection (`recursion_limit: 15` + `GraphRecursionError`) and file logging (`team.log`).

---

## Quick Start

### 1. Clone the Repository
```bash
git clone https://github.com/Prasanth-bug/24P31A42K9_DriveReady_OPC_2026.git
cd 24P31A42K9_DriveReady_OPC_2026
```

### 2. Install Dependencies
```bash
pip install -q openai langchain langchain-groq langgraph chromadb gspread python-dotenv pydantic
```

### 3. API Key Setup
Copy `.env.example` to `.env` and set your `GROQ_API_KEY` (or set `agent1` in Google Colab Secrets):
```bash
# Windows PowerShell
$env:GROQ_API_KEY = "your_groq_api_key_here"

# Linux / macOS
export GROQ_API_KEY="your_groq_api_key_here"
```

### 4. Run Daily Tasks
- **Day 1**:
  ```bash
  cd day1 && python task1.py
  ```
- **Day 2**:
  ```bash
  cd day2 && python task2.py
  ```
- **Day 3**:
  ```bash
  cd day3 && python task3.py
  ```
- **Day 4**:
  ```bash
  cd day4 && python task4.py
  ```
- **Day 5**:
  ```bash
  cd day5 && python task5.py
  ```
- **Day 6**:
  ```bash
  cd day6 && python task6.py
  ```
- **Day 7**:
  ```bash
  cd day7 && python app.py
  ```
- **Day 8**:
  ```bash
  cd day8 && python task8.py
  ```
