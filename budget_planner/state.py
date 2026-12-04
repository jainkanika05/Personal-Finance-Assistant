from typing import Optional, TypedDict, Annotated
from langgraph.graph.message import add_messages

class BudgetState(TypedDict):
    user_input: str
    conversation: Annotated[list[dict[str, str]],add_messages, "The conversation history between the user and the assistant"]
    response : str