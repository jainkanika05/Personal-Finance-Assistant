from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

class FinancialHealthAgentState(TypedDict):
    # The add_messages reducer appends new messages (AI responses, tool calls) to the list
    messages: Annotated[list[BaseMessage], add_messages]
    
    # The raw query provided by the user
    user_input: str
    
    # The retrieved data from your RAG script
    context: str
    
    # Stores the final calculated score result
    score_result: str