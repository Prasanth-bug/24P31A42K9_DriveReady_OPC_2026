# `app.py` — Customer CLI & Owner Approval Loop

## Overview
`app.py` is the command-line entry point for the **Diya Creations** crochet order agent. It handles incoming customer messages, manages per-order conversation threads, pauses when owner approval is required, and prints the final response back to the customer.

---

## How It Works

### 1. Conversation Thread Isolation
```python
config = {"configurable": {"thread_id": str(uuid.uuid4())}}
```
* Every new customer message gets a unique `thread_id` using `uuid.uuid4()`.
* This allows LangGraph's `InMemorySaver` checkpointer (configured in `graph.py`) to save the paused state of an order while waiting for your approval without mixing up different orders.

### 2. Running the Graph & Handling Interrupts
```python
result = graph.invoke({"message": msg}, config)
if "__interrupt__" in result:
    ...
    result = graph.invoke(Command(resume=answer), config)
```
* The graph runs until it hits the `owner_approval` interrupt node.
* When `"__interrupt__"` appears in `result`, `app.py` displays the parsed order details (`name`, `qty`, `item`, `color`, `date`, `notes`, and `total` in `Rs`) and prompts you with `yes / no: `.
* Passing `Command(resume=answer)` resumes the exact same `thread_id` from where it paused.

### 3. Error Handling
* If a customer sends an incomplete message (such as missing a name, valid item, quantity, or date) or an API error occurs, the `try/except` block catches it and asks the customer to resend the required details.

---

## How to Run
Make sure your `.env` file has `GROQ_API_KEY` set, then start the CLI:
```bash
python app.py
```
Type `quit` at the `Customer (or 'quit'):` prompt to exit.