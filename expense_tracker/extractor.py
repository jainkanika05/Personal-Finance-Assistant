import os
from typing import List
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

try:
    from .prompt import SYSTEM_PROMPT
    from .schemas import Transaction
except ImportError:
    from prompt import SYSTEM_PROMPT
    from schemas import Transaction

load_dotenv()

llm = ChatOpenAI(
    model="gpt-4.1-mini",
    temperature=0
)

structured_llm = llm.with_structured_output(Transaction)


def extract_transaction(user_input: str, conversation_history: List[dict[str, str]]) -> Transaction:
    history = ""
    if conversation_history:
        history = "\n".join(
            [f"{msg['role'].capitalize()}: {msg['content']}" for msg in conversation_history]
        )
    messages = [
        ("system", SYSTEM_PROMPT + f"\nConversation history:\n{history}" if history else ""),
        ("human", user_input),
    ]

    result = structured_llm.invoke(messages)
    print("Extracted transaction:", result)

    return Transaction.model_validate(result)