from expense_tracker.app import build_config, run_agent_once, save_result_to_transactions
from expense_tracker.graph import graph
from expense_tracker.schemas import Transaction


def test_in_memory_saver_persists_state_for_same_thread(monkeypatch):
    def fake_extract(user_input: str, conversation_history=None) -> Transaction:
        if "coffee" in user_input.lower():
            return Transaction(amount=100.0, transaction_type="Expense", category="Food")
        if "lunch" in user_input.lower():
            return Transaction(amount=200.0, transaction_type="Expense", category="Food")
        return Transaction(amount=None, transaction_type=None, category=None)

    monkeypatch.setattr("expense_tracker.graph.extract_transaction", fake_extract)

    first_result = run_agent_once("I spent ₹100 on coffee", thread_id="thread-1")
    assert first_result["transaction"].amount == 100.0

    second_result = run_agent_once("I spent ₹200 on lunch", thread_id="thread-1")
    assert second_result["transaction"].amount == 200.0

    persisted_state = graph.get_state(build_config("thread-1"))
    assert persisted_state is not None
    assert persisted_state.values["transaction"].amount == 200.0

    other_thread_state = graph.get_state(build_config("thread-2"))
    assert other_thread_state is None or other_thread_state.values == {}


def test_save_result_to_transactions_inserts_transaction_data():
    class FakeCursor:
        def __init__(self):
            self.executed_queries = []

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def execute(self, query, params=None):
            self.executed_queries.append((query, params))

    class FakeConnection:
        def __init__(self):
            self.cursor_obj = FakeCursor()

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def cursor(self):
            return self.cursor_obj

    connection = FakeConnection()
    result = {
        "transaction": Transaction(
            amount=150.0,
            currency="INR",
            merchant="Cafe",
            category="Food",
            payment_mode="Card",
            transaction_type="Expense",
            notes="Coffee",
        )
    }

    save_result_to_transactions(result, thread_id="thread-123", conn=connection)

    assert len(connection.cursor_obj.executed_queries) >= 1
    query, params = connection.cursor_obj.executed_queries[-1]
    assert "INSERT INTO transactions" in query
    assert "thread_id" in query
    assert params[0] == "thread-123"
    assert params[1] == 150.0
    assert params[2] == "INR"
