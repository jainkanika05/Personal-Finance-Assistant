import os
import sys
from pathlib import Path
from logging import config
from typing import Any, Dict

from langchain_core.runnables import RunnableConfig

from langgraph.checkpoint.postgres import PostgresSaver

try:
    from langsmith import Client
except ImportError:
    Client = None

if __package__ in {None, ""}:
    sys.path.append(str(Path(__file__).resolve().parent.parent))
    from expense_tracker.graph import DB_URI, create_graph, graph
else:
    from .graph import DB_URI, create_graph, graph



def build_config(thread_id: str) -> RunnableConfig:
    return {
        "configurable": {
            "thread_id": thread_id,
        }
    }


def _get_transaction_value(transaction: Any, field_name: str) -> Any:
    if isinstance(transaction, dict):
        return transaction.get(field_name)
    return getattr(transaction, field_name, None)


def save_result_to_transactions(result: Dict[str, Any], thread_id: str, conn=None) -> None:
    transaction = result.get("transaction")
    if transaction is None or result.get("question") is not None:
        return

    if conn is None:
        try:
            import psycopg
        except ImportError:
            return

        with psycopg.connect(DB_URI) as new_conn:
            save_result_to_transactions(result, thread_id, conn=new_conn)
        return

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id SERIAL PRIMARY KEY,
                    thread_id TEXT,
                    amount DOUBLE PRECISION,
                    currency TEXT,
                    merchant TEXT,
                    category TEXT,
                    payment_mode TEXT,
                    transaction_type TEXT,
                    date TIMESTAMP,
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            cursor.execute(
                "ALTER TABLE transactions ADD COLUMN IF NOT EXISTS thread_id TEXT"
            )
            cursor.execute(
                """
                INSERT INTO transactions (
                    thread_id, amount, currency, merchant, category, payment_mode, transaction_type, date, notes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    thread_id,
                    _get_transaction_value(transaction, "amount"),
                    _get_transaction_value(transaction, "currency"),
                    _get_transaction_value(transaction, "merchant"),
                    _get_transaction_value(transaction, "category"),
                    _get_transaction_value(transaction, "payment_mode"),
                    _get_transaction_value(transaction, "transaction_type"),
                    _get_transaction_value(transaction, "date"),
                    _get_transaction_value(transaction, "notes"),
                ),
            )
            conn.commit()
    except Exception as exc:
        print(f"Could not save transaction to the transactions table: {exc}")


def run_agent_once(sentence: str, thread_id: str = "user-123", graph=None) -> Dict[str, Any]:
    graph_to_use = graph if graph is not None else globals().get("graph")
    if graph_to_use is None:
        raise RuntimeError("No graph available")

    config = build_config(thread_id)
    state_snapshot = graph_to_use.get_state(config)
    prior_values = state_snapshot.values if state_snapshot else {}

    print("current state snapshot:", prior_values)

    result = graph_to_use.invoke(
        {
            "user_input": sentence,
            "transaction": prior_values.get("transaction"),
            "question": prior_values.get("question"),
            "conversation_history": prior_values.get("conversation_history", []),
        },
        config=config,
    )

    return result


load_dotenv = os.getenv("LOAD_DOTENV", "true").lower() == "true"

def main() -> None:
    if Client is not None:
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault("LANGCHAIN_PROJECT", "personal-finance-assistant")
        os.environ.setdefault("LANGCHAIN_API_KEY", "")

    thread_id = input("Thread ID [user-123]: ").strip() or "user-123"
    print(
        f"Using thread_id={thread_id}. Messages in this thread will be remembered during this session."
    )

    try:
        import psycopg

        with PostgresSaver.from_conn_string(DB_URI) as checkpointer:
            checkpointer.setup()
            graph_to_use = create_graph(checkpointer)
            print("Using Postgres persistence")

            with psycopg.connect(DB_URI) as db_conn:
                while True:
                    sentence = input("You: ")

                    if sentence == "exit":
                        break

                    result = run_agent_once(sentence, thread_id=thread_id, graph=graph_to_use)

                    if result.get("question"):
                        print("\nAgent:", result.get("question"))
                    else:
                        print("\nTransaction extracted successfully!")
                        print(result.get("transaction"))
                        save_result_to_transactions(result, thread_id=thread_id, conn=db_conn)

                config = build_config(thread_id)
                state = graph_to_use.get_state(config)
                print("Persisted state:", state.values)
    except Exception as exc:
        print(f"Postgres unavailable, falling back to in-memory state: {exc}")
        graph_to_use = create_graph()

        while True:
            sentence = input("You: ")

            if sentence == "exit":
                break

            result = run_agent_once(sentence, thread_id=thread_id, graph=graph_to_use)

            if result.get("question"):
                print("\nAgent:", result.get("question"))
            else:
                print("\nTransaction extracted successfully!")
                print(result.get("transaction"))
                save_result_to_transactions(result, thread_id=thread_id)

        config = build_config(thread_id)
        state = graph_to_use.get_state(config)
        print("Persisted state:", state.values)


if __name__ == "__main__":
    main()
