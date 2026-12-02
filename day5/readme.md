# Day 5 · Memory and RAG: An Agent that Remembers and Looks Things Up

## Overview
Day 5 delivers a complete **Diya Creations Crochet Shop Assistant** by unifying conversational memory and knowledge retrieval:
- **Conversation Memory (Threads)**: Uses LangGraph's `InMemorySaver` checkpointer and `thread_id` to isolate separate customer conversations.
- **Retrieval-Augmented Generation (RAG)**: Integrates an embedded **ChromaDB** vector database indexing 16 handmade crochet shop policies (custom colors, making time, bulk orders, stall pickup, delivery, washing care, gift wrap, payment, and owner approval).
- **Deterministic Action Tools**: Reuses catalog lookup (`get_item_details`, `get_item_price`) and Pydantic-validated enquiry logging (`log_enquiry`).
- **Safety Fallback & Automated Testing**: Enforces a strict refusal rule for unsupported questions and verifies behavior with a 5-question automated regression test suite.

---

## Conceptual Deep Dive & Core Topics

### 1. Three Kinds of Memory
| Kind of Memory | What It Holds | Lifetime | Real-World Analogy | Diya Creations Example |
| :--- | :--- | :--- | :--- | :--- |
| **Conversation Memory** (Short-term) | Dialogue within the active chat | Single session | Stall owner's **notepad** during a chat | *"Ananya asked for strawberry keychains a minute ago"* |
| **Customer Memory** (Long-term) | Preferences saved across visits | Weeks / Months | The **regular customer register** | *"Ananya prefers pastel yarn and gift wrap"* |
| **Knowledge** (Documents / RAG) | Official shop policies | Until policies change | The **shop FAQ booklet** on the table | *"Handmade items take 2 to 4 days of making time"* |

### 2. Conversation Memory: Threads (`checkpointer` + `thread_id`)
- Pass `checkpointer=InMemorySaver()` when building the agent via `create_agent`.
- Pass a unique `thread_id` in `config={"configurable": {"thread_id": "customer_101"}}`.
- Thread `customer_101` (Ananya) never leaks into thread `customer_202` (Karthik).

### 3. Vector Database: ChromaDB (`diya_creations_faq`)
```python
chroma_client = chromadb.Client()
shop_faq = chroma_client.get_or_create_collection(name="diya_creations_faq")
shop_faq.upsert(ids=list(SHOP_FAQS.keys()), documents=list(SHOP_FAQS.values()))
results = shop_faq.query(query_texts=["How should I wash my crochet keychain?"], n_results=3)
```

### 4. RAG: Retrieve → Augment → Generate
1. **Retrieve**: `search_shop_faq` searches ChromaDB for the top 3 matching policies.
2. **Augment**: Tool outputs enter the LLM context.
3. **Generate**: The model answers strictly from retrieved policies or returns:
   > *"I don't have that information. Please check with Diya Creations."*

### 5. Single-Agent Sign-Off: All 5 Pillars
| Pillar | Technology / Implementation | Function |
| :--- | :--- | :--- |
| **Brain** | `ChatGroq` (`openai/gpt-oss-20b`) | Reasoning and tool selection |
| **Instructions** | System Prompt (Role, Rules, Format) | Shop guidelines and grounded fallback |
| **Tools** | `get_item_details`, `get_item_price`, `log_enquiry`, `search_shop_faq` | Catalog lookups, logging, and FAQ search |
| **Memory** | LangGraph `InMemorySaver` with `thread_id` | Isolated customer conversation threads |
| **Knowledge** | ChromaDB Collection (`diya_creations_faq`) | Semantic policy retrieval (RAG) |

---

## Program Walkthrough (`task5.py`)
1. **Setup & Authentication**: Loads `GROQ_API_KEY` (or `agent1`), initializes `ChatGroq`, and optionally connects to Google Sheets (`"Diya Creations Enquiries"`).
2. **Catalog & Pydantic Schema**: Defines `CATALOG` (Strawberry Keychain Rs 150, Watermelon Keychain Rs 150, Mini Crochet Charm Rs 120, Floral Hair Accessory Rs 180) and `CrochetOrderEnquiry`.
3. **ChromaDB Vector Store (RAG)**: Indexes 16 policies into `diya_creations_faq`.
4. **Agent Tools**: `get_item_details`, `get_item_price`, `log_enquiry`, `search_shop_faq`.
5. **Agent with Checkpointer**: `create_agent(..., checkpointer=InMemorySaver())`.
6. **Multi-Tenant Chat Interface**: `chat(thread_id, message)`.
7. **Multi-Customer Demo**: Tests `customer_101`, `customer_202`, and out-of-scope `customer_303`.
8. **Automated Regression Suite**: Runs 5 test cases checking policy recall and safe fallback.

---

## Setup & Running

### 1. Install Dependencies
```bash
pip install -qU langchain langchain-groq langgraph chromadb gspread python-dotenv
```

### 2. Configure API Key
Set `GROQ_API_KEY` in `.env` (or `agent1` in Google Colab Secrets).

### 3. Run the Script
```bash
python task5.py
```

---

## Evaluation Test Suite & Verification
| Test # | Question | Validation Keyword | Expected Behavior |
| :--- | :--- | :--- | :--- |
| **Test 1** | *"How long does making a crochet order take?"* | `2 to 4 days`, `making time` | Retrieves making time policy |
| **Test 2** | *"Can I get gift wrapping for my order?"* | `gift wrap`, `notes` | Retrieves gift wrapping policy |
| **Test 3** | *"How do I wash my handmade crochet item?"* | `hand-wash`, `cold water` | Retrieves washing & care policy |
| **Test 4** | *"What yarn material do you use?"* | `cotton`, `yarn` | Retrieves yarn material policy |
| **Test 5** | *"Do you offer international express air shipping to Europe?"* | `don't have`, `check with diya creations` | Triggers safe fallback; refuses to hallucinate |

**Benchmark**: Requires `pass_rate >= 80%`.
