# Day 3 · Your First Agent: What an Agent Is, and LangChain

## Overview
Day 3 transitions from one-off chatbot prompts to **LangChain LCEL chains**, **systematic regression testing via test datasets (`tests.csv`)**, **prompt improvement cycles**, **temperature sensitivity analysis**, and **job classification (Agent vs. LLM call vs. Plain code)**.

The implementation in `task3.py` applies all Day 3 concepts directly to the **Diya Creations Handmade Crochet Shop Assistant**.

---
## Task Implementation Details (`task3.py`)

The code in `task3.py` is organized into 9 structured sections:

### 1. Business System Prompt & Diya Creations Catalog
- **Authentication & Model**: Reads `GROQ_API_KEY` (or `agent1`) from `.env` / environment variables or Google Colab Secrets and connects to `openai/gpt-oss-20b`.
- **Catalog (`CATALOG`)**: Structured inventory matching Day 7:
  - **Strawberry Keychain**: Rs 150 | Keychain | Red, Pink, Pastel Pink
  - **Watermelon Keychain**: Rs 150 | Keychain | Red & Green, Pastel
  - **Mini Crochet Charm**: Rs 120 | Charm / Mini Plushie | Pastel, Yellow, Lavender, Custom
  - **Floral Hair Accessory**: Rs 180 | Hair Accessory | Pink, White, Sunflower Yellow, Custom
- **System Prompt**: Defines the Diya Creations assistant persona, dynamic `{shop_catalog}` facts, 8 operational rules, dynamic `{extra_rule}` placeholder for iterative improvements, and concise formatting constraints.

### 2. LangChain Chain Construction (`create_chain`)
Builds a reusable LangChain pipeline using the pipe operator (`|`):
```python
chain = prompt | llm | StrOutputParser()
```
- **`ChatGroq`**: Language model initialized with parameterized temperature.
- **`ChatPromptTemplate`**: Formatted with the system prompt, `MessagesPlaceholder("history")` for conversational context, and human query `{question}`.
- **`prompt.partial(...)`**: Dynamically binds the crochet catalog JSON and optional rule additions without recreating the template.
- **`StrOutputParser`**: Extracts clean string output from the LLM's response.

### 3. Automated Test Suite (`tests.csv`)
Automatically generates a 10-question evaluation dataset (`tests.csv`) representing real Diya Creations inquiries paired with mandatory keywords/phrases (`must_include`):
| # | Customer Question | Must Include | Evaluates |
|---|---|---|---|
| 1 | What is the price of a strawberry keychain? | `150` | Keychain pricing |
| 2 | Tell me about the watermelon keychain. | `watermelon` | Product knowledge |
| 3 | Which crochet item costs Rs 120? | `charm` | Reverse price lookup |
| 4 | What is the price of the floral hair accessory? | `180` | Accessory pricing |
| 5 | Which items are keychains? | `strawberry` | Category filter query |
| 6 | Can I customize the yarn color of a mini crochet charm? | `custom` | Customization lookup |
| 7 | Which item is a hair accessory? | `floral` | Category recall |
| 8 | Do you sell crochet tote bags? | `diya creations` | Fallback rule compliance |
| 9 | What colors are available for the floral hair accessory? | `sunflower` | Color option recall |
| 10 | Which is the most affordable item in your catalog? | `120` | Price comparison |

### 4. Test Runner & Pass Rate Calculation (`run_tests`)
Reads `tests.csv`, queries the chain for each test case with a clean history (`"history": []`), performs case-insensitive verification, displays `PASS` or `FAIL` for each question, and calculates the overall percentage pass rate:
$$\text{Pass Rate} = \left(\frac{\text{Passed Tests}}{\text{Total Tests}}\right) \times 100\%$$

### 5. Baseline Evaluation
Runs the initial crochet shop chain at `temperature=0.2` and measures the starting baseline pass rate (`baseline_rate`).

### 6. Prompt Improvement Cycle
- **Change Made**: Injects an extra rule via `{extra_rule}`:
  ```text
  IMPORTANT:
  When a requested crochet item is not in the catalog,
  clearly include the exact phrase 'confirm with Diya Creations'.
  ```
- **Regression Evaluation**: Re-runs the test suite against `improved_chain` (`improved_rate`) and quantitatively compares the pass rate before and after the prompt change.

### 7. Temperature Sensitivity Analysis (`temperature = 1.0`)
- Explores model behavior under higher randomness (`temperature = 1.0`).
- Runs the test suite **twice** on the same creative chain to observe answer variance across runs (`Run 1` vs `Run 2`).

### 8. Agent or Not? (Job Classification)
Categorizes three common Diya Creations operations based on architectural complexity:
1. **"Calculate the total price of 3 strawberry keychains (3 * 150)"** $\rightarrow$ **Plain code**
   *(Exact arithmetic with fixed catalog unit price; no AI required).*
2. **"Describe the colors and price of the floral hair accessory"** $\rightarrow$ **One LLM call**
   *(Single text generation request from known catalog facts).*
3. **"Understand gift requirements, look up multiple crochet items, check custom color options, and log an order"** $\rightarrow$ **Agent**
   *(Dynamic multi-step goal requiring understanding, tool lookups, comparisons, and persistence).*

### 9. Interactive Diya Creations Chat
Interactive conversation loop allowing live testing with customer memory:
- Appends each turn to `history` (`("human", user_text)` and `("ai", answer)`).
- Exits cleanly on typing `exit`, `bye`, or `quit`.

---

## File Structure
```
day3/
├── task3.py     # Complete Day 3 implementation (Catalog, Chain, Evals, Comparisons & Chat)
├── tests.csv    # Generated evaluation dataset (10 questions + must_include assertions)
└── readme.md    # Detailed documentation matching task3.py
```

---

## Setup & Execution

### 1. Install Dependencies
```bash
pip install -qU langchain langchain-groq python-dotenv
```

### 2. Configure API Key
Set `GROQ_API_KEY` in `.env` (or `agent1` in Google Colab Secrets / terminal env):
```bash
# Windows PowerShell
$env:GROQ_API_KEY = "your_groq_api_key_here"

# Linux / macOS
export GROQ_API_KEY="your_groq_api_key_here"
```

### 3. Run the Script
```bash
python task3.py
```

## Sample Console Output

```text
tests.csv created successfully.

========== BASELINE TEST ==========
PASS | What is the price of a strawberry keychain? -> The Strawberry Keychain is priced at Rs 150.
PASS | Tell me about the watermelon keychain. -> The Watermelon Keychain is Rs 150 and comes in Red & Green or Pastel yarn...
...
Pass rate: 9/10 = 90%

========== IMPROVED PROMPT TEST ==========
PASS | Do you have crochet tote bags? -> Tote bags are not in our current catalog. Please confirm with Diya Creations.
...
Pass rate: 10/10 = 100%

========== IMPROVEMENT COMPARISON ==========
Before improvement: 90 %
After improvement: 100 %
Result: Pass rate increased.

========== TEMPERATURE COMPARISON ==========
Run 1: 90 %
Run 2: 100 %

========== AGENT OR NOT? ==========
Calculate the total price of 3 strawberry keychains (3 * 150) -> Plain code
Describe the colors and price of the floral hair accessory -> One LLM call
Understand gift requirements, look up multiple crochet items, check custom color options, and log an order -> Agent

========== DIYA CREATIONS ASSISTANT ==========
You: Hi, I'm Ananya. How much is the floral hair accessory?
Assistant: Hello Ananya! The Floral Hair Accessory is priced at Rs 180 and comes in Pink, White, Sunflower Yellow, or Custom colors.
```
