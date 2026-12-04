import os

try:
    from .extractor import extract_transaction
    from .state import ExpenseState
except ImportError:
    from extractor import extract_transaction
    from state import ExpenseState

from langgraph.graph import END, StateGraph
from langgraph.checkpoint.memory import InMemorySaver

from langgraph.checkpoint.postgres import PostgresSaver

def extract_node(state):
    transaction = extract_transaction(state["user_input"], conversation_history=state.get("conversation_history", []))
    history=state.get("conversation_history", []) + [{"role": "user", "content": state["user_input"]}]

    return {
        "transaction": transaction,
        "conversation_history": history,
    }

def validate_node(state):
    history = list(state.get("conversation_history", [])) + [{"role": "user", "content": state["user_input"]}]
    transaction = state["transaction"]

    if transaction.amount is None:
       question = "What is the amount of the transaction?"
    elif transaction.transaction_type is None:
       question = "Is this an expense or income?"
    else:
         question = None

    if question is not None:
        history.append({"role": "assistant", "content": question})

    return {
        "question": question,
        "conversation_history": history
    }

def route(state):

    if state["question"] is None:
        return "done"

    return "ask"


builder = StateGraph(ExpenseState)

builder.add_node("extract", extract_node)
builder.add_node("validate", validate_node)

builder.set_entry_point("extract")

builder.add_edge("extract", "validate")

builder.add_conditional_edges(
    "validate",
    route,
    {
        "ask": END,
        "done": END,
    },
)

DB_URI = os.getenv("POSTGRES_URI", "postgresql://postgres:$martWITCH@localhost:5432/expense_tracker")


def create_graph(checkpointer=None):
    if checkpointer is None:
        checkpointer = InMemorySaver()
    elif hasattr(checkpointer, "setup"):
        checkpointer.setup()

    return builder.compile(checkpointer=checkpointer)


graph = create_graph()

