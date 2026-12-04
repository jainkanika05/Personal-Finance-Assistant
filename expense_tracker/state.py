from typing import List, Optional, TypedDict, cast

try:
    from .schemas import Transaction
except ImportError:
    from schemas import Transaction


class ExpenseState(TypedDict):
    user_input: str
    transaction: Optional[Transaction]
    question: Optional[str]
    conversation_history: List[dict[str, str]]