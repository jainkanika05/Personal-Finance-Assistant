import json
import sys
import os
from pathlib import Path

from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage

# Fix for absolute imports
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.append(parent_dir)

# Local imports
from budget_planner.rag_script import retrieve_spending_summary
from state import FinancialHealthAgentState
from prompt import FINANCIAL_HEALTH_PROMPT
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import tools_condition, ToolNode

# --- 1. NEW RETRIEVER TOOL ---
@tool
def search_financial_records(query: str) -> str:
    """
    Tool: Searches the user's financial documents, spending summaries, and history.
    Call this tool FIRST if you are missing any numbers needed to calculate a score 
    (e.g., if you need 'monthly income' or 'debt payments').
    """
    try:
        # Call your existing RAG script
        result = retrieve_spending_summary(query)
        if not result or result.isspace():
            return "No relevant financial data found for that query."
        return result
    except Exception as e:
        return f"Error retrieving data: {str(e)}"

# --- 2. EXISTING CALCULATION TOOLS ---
@tool
def calculate_dti_ratio(monthly_gross_income: float, monthly_debt_payments: float) -> str:
    """
    Tool: Calculates the user's Debt-to-Income (DTI) ratio.
    Call this when evaluating a user's borrowing health or debt burden.
    """
    if monthly_gross_income <= 0:
        return json.dumps({"error": "Income must be greater than zero."})
    
    dti = (monthly_debt_payments / monthly_gross_income) * 100
    
    if dti <= 36:
        score, status = 100, "Healthy"
    elif dti <= 43:
        score, status = 70, "Moderate Risk"
    else:
        score, status = max(0, 100 - (dti - 36) * 2), "High Risk"
        
    return json.dumps({
        "metric": "Debt-to-Income",
        "value": f"{round(dti, 1)}%",
        "status": status,
        "dimension_score": score,
    })

@tool
def assess_emergency_fund(liquid_savings: float, monthly_essential_expenses: float) -> str:
    """
    Tool: Calculates how many months the user can survive on current savings.
    Call this when evaluating a user's financial safety net or liquidity.
    """
    if monthly_essential_expenses <= 0:
        return json.dumps({"error": "Monthly expenses must be greater than zero."})
        
    months_saved = liquid_savings / monthly_essential_expenses
    
    # Scoring Logic
    if months_saved >= 6:
        score = 100
        status = "Optimal"
    elif months_saved >= 3:
        score = 75
        status = "Adequate"
    else:
        # Scale score proportionally for less than 3 months
        score = (months_saved / 3) * 50
        status = "Vulnerable"
        
    return json.dumps({
        "metric": "Emergency Fund Runway",
        "value": f"{round(months_saved, 1)} months",
        "status": status,
        "dimension_score": round(score, 1),
        "recommendation": "Aim for 3-6 months of essential living expenses."
    })

@tool
def calculate_savings_rate(monthly_net_income: float, monthly_total_expenses: float) -> str:
    """
    Tool: Calculates the percentage of income the user saves each month.
    Call this when evaluating cash flow and spending habits.
    """
    if monthly_net_income <= 0:
         return json.dumps({"error": "Income must be greater than zero."})
         
    saved_amount = monthly_net_income - monthly_total_expenses
    savings_rate = (saved_amount / monthly_net_income) * 100
    
    # Scoring Logic
    if savings_rate >= 20:
        score = 100
        status = "Excellent"
    elif savings_rate >= 10:
        score = 70
        status = "Good"
    elif savings_rate > 0:
        score = 40
        status = "Needs Improvement"
    else:
        score = 0
        status = "Deficit"
        
    return json.dumps({
        "metric": "Savings Rate",
        "value": f"{round(savings_rate, 1)}%",
        "status": status,
        "dimension_score": score,
        "recommendation": "Target saving 20% of your net income."
    })

@tool
def calculate_credit_utilization(total_credit_card_balances: float, total_credit_limits: float) -> str:
    """
    Tool: Calculates the user's credit utilization ratio.
    Call this to assess credit card debt health. Do not include mortgages or auto loans.
    """
    if total_credit_limits <= 0:
        return json.dumps({"error": "Total credit limit must be greater than zero."})

    utilization = (total_credit_card_balances / total_credit_limits) * 100

    # Scoring Logic (0-100 scale)
    if utilization <= 10:
        score, status = 100, "Excellent"
    elif utilization <= 30:
        score, status = 80, "Good"
    elif utilization <= 50:
        score, status = 50, "Needs Improvement"
    else:
        score, status = max(0, 50 - (utilization - 50)), "High Risk"

    return json.dumps({
        "metric": "Credit Utilization",
        "value": f"{round(utilization, 1)}%",
        "status": status,
        "dimension_score": round(score, 1),
        "recommendation": "Keep credit utilization below 30% to protect credit scores."
    })

@tool
def calculate_housing_ratio(monthly_gross_income: float, monthly_housing_costs: float) -> str:
    """
    Tool: Calculates the housing-cost-to-income ratio (Front-end DTI).
    Call this when evaluating if a user's rent or mortgage is affordable.
    """
    if monthly_gross_income <= 0:
         return json.dumps({"error": "Income must be greater than zero."})

    ratio = (monthly_housing_costs / monthly_gross_income) * 100

    # Scoring Logic
    if ratio <= 28:
        score, status = 100, "Healthy"
    elif ratio <= 35:
        score, status = 70, "Moderate Burden"
    else:
        # Heavily penalize ratios over 35%
        score, status = max(0, 70 - (ratio - 35) * 2), "Severely Cost-Burdened"

    return json.dumps({
        "metric": "Housing Ratio",
        "value": f"{round(ratio, 1)}%",
        "status": status,
        "dimension_score": round(score, 1),
        "recommendation": "Standard financial advice recommends keeping housing costs below 28% of gross income."
    }) 

@tool
def analyze_budget_variance(monthly_net_income: float, essential_expenses: float, discretionary_expenses: float) -> str:
    """
    Tool: Analyzes how close the user's spending is to the ideal 50/30/20 budget framework.
    Call this to evaluate overall budget allocation.
    """
    if monthly_net_income <= 0:
        return json.dumps({"error": "Net income must be greater than zero."})

    needs_pct = (essential_expenses / monthly_net_income) * 100
    wants_pct = (discretionary_expenses / monthly_net_income) * 100
    savings_pct = 100 - (needs_pct + wants_pct)

    # Calculate variance from the ideal 50/30/20 benchmark
    needs_variance = max(0, needs_pct - 50)
    wants_variance = max(0, wants_pct - 30)
    savings_variance = max(0, 20 - savings_pct)

    # Calculate penalty: heavier penalty for undersaving than overspending on wants
    penalty = needs_variance + wants_variance + (savings_variance * 1.5)
    score = max(0, 100 - penalty)

    if score >= 90:
        status = "Excellent Allocation"
    elif score >= 70:
        status = "Reasonable Allocation"
    else:
        status = "Imbalanced Budget"

    return json.dumps({
        "metric": "50/30/20 Budget Variance",
        "value": f"Needs: {round(needs_pct,1)}%, Wants: {round(wants_pct,1)}%, Savings: {round(savings_pct,1)}%",
        "status": status,
        "dimension_score": round(score, 1),
        "recommendation": "Aim to spend 50% on needs, 30% on wants, and save 20%."
    })

tools = [
    search_financial_records,
    calculate_dti_ratio, 
    assess_emergency_fund, 
    calculate_savings_rate,
    calculate_credit_utilization,  # NEW
    calculate_housing_ratio,       # NEW
    analyze_budget_variance        # NEW
]

llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
llm_with_tools = llm.bind_tools(tools)


def financial_health_assessment(state: FinancialHealthAgentState):
    """
    The main reasoning engine. It no longer relies on a pre-fetched context string.
    """
    user_input = state.get("user_input", "")
    messages = state.get("messages", [])
    
    sys_prompt = FINANCIAL_HEALTH_PROMPT.format(user_input=user_input)

    
    try:
        # Pass the system prompt and the growing message history
        result = llm_with_tools.invoke([SystemMessage(content=sys_prompt)] + messages)
        return {"messages": [result]}
    except Exception as e:
        print("Error occurred while invoking LLM:", e)
        return {"messages": []}


tool_node = ToolNode(tools)

workflow = StateGraph(FinancialHealthAgentState)

# Notice we only have the agent and the tools node now.
workflow.add_node("agent", financial_health_assessment)
workflow.add_node("tools", tool_node)

# START goes directly to the agent
workflow.add_edge(START, "agent")

workflow.add_conditional_edges(
    "agent",
    tools_condition,
    {
        "tools": "tools", 
        "__end__": END    
    }
)

workflow.add_edge("tools", "agent")

graph = workflow.compile()


initial_state: FinancialHealthAgentState = {
    "user_input": "What is my credit utilization score?", 
    "messages": [], 
    "context": "", 
    "score_result": ""
}


            
final_state = graph.invoke(initial_state)
print("\n🤖 FINAL RESPONSE:")
print(final_state["messages"][-1].content)