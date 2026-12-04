from graph import graph
from state import BudgetState
InputState:BudgetState = {
    "user_input": "",
    "conversation": [],
    "response": "",
}

while True:
    user_input = input("You: ")
    if user_input.lower() == "exit":
        break
    InputState["user_input"] = user_input
    result = graph.invoke(InputState)
    print("Assistant:", result)