from langchain.tools import tool
from langgraph.graph import StateGraph, START, END
from langchain_openai import ChatOpenAI
from state import BudgetState
from prompt import SYSTEM_BUDGET_PROMPT
from schema import BudgetSchema
from rag_script import retrieve_spending_summary
from dotenv import load_dotenv


load_dotenv()


def retrieve_spending_summary_tool(query: str):
    """
    Retrieve relevant information from the spending summary based on the user's query.
    """
    # print("Retrieving spending summary for query:", query)
    return retrieve_spending_summary(query)


llm = ChatOpenAI(model="gpt-4.1-mini", temperature=0.0)



structured_llm = llm.with_structured_output(BudgetSchema)

def budget_plan(state: BudgetState):
    # print("Budget Plan State:", state)
    llm_budget = structured_llm
    user_input = state["user_input"]
    conversation_history = state['conversation'].copy()
    conversation_history.append({"role": "user", "content": user_input})
    spending_summary = retrieve_spending_summary_tool(user_input)
    # print("Retrieved spending summary:", spending_summary)
    try:
        result = llm_budget.invoke( 
            SYSTEM_BUDGET_PROMPT.format(
                context=spending_summary,
                user_question=user_input,
            )
        )
        # print("LLM Result:", result)
        state['conversation'].append({"role": "assistant", "content": str(result)})
        return {
            "user_input": user_input,
            "conversation": state['conversation'],
            "response": str(result)
        }
    except Exception as e:
        print("Error occurred while invoking LLM:", e)
    


    
workflow = StateGraph(BudgetState)

workflow.add_node("budget_plan", budget_plan)
workflow.add_edge(START, "budget_plan")
workflow.add_edge("budget_plan", END)


graph = workflow.compile()


# graph.invoke({"user_input": "I want to save more money for a vacation next year. Can you help me create a budget plan?", "conversation": [], "response": ""})