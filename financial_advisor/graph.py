import json
import sys
import os
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.graph.message import add_messages
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import tools_condition, ToolNode
from dotenv import load_dotenv

current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.abspath(os.path.join(current_dir, '..'))
sys.path.append(parent_dir)

# Local imports
from budget_planner.rag_script import retrieve_spending_summary

load_dotenv()

# --- 1. STATE DEFINITION ---
class FinancialAdvisorState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_input: str
    context: str 

# --- 2. WEALTH & INVESTMENT TOOLS ---
@tool
def forecast_investment_growth(initial_principal: float, monthly_contribution: float, years: int, estimated_annual_return: float) -> str:
    """
    Tool: Calculates the future value of an investment using compound interest.
    Call this when a user wants to know how much their money will grow over time.
    """
    if years <= 0 or estimated_annual_return < 0:
        return json.dumps({"error": "Years must be > 0 and return rate must be positive."})
        
    monthly_rate = (estimated_annual_return / 100) / 12
    months = years * 12
    
    if monthly_rate == 0:
        future_value = initial_principal + (monthly_contribution * months)
    else:
        future_value = initial_principal * ((1 + monthly_rate) ** months) + \
                       monthly_contribution * (((1 + monthly_rate) ** months - 1) / monthly_rate)
                       
    total_contributions = initial_principal + (monthly_contribution * months)
    total_interest = future_value - total_contributions

    return json.dumps({
        "action": "Investment Forecast",
        "future_value": round(future_value, 2),
        "total_contributed": round(total_contributions, 2),
        "total_interest_earned": round(total_interest, 2),
        "insight": f"Over {years} years, compounding interest adds {round(total_interest, 2)} to your wealth."
    })

@tool
def calculate_required_monthly_savings(target_amount: float, years: int, estimated_annual_return: float, current_principal: float = 0.0) -> str:
    """
    Tool: Calculates how much the user needs to save/invest monthly to reach a specific financial goal.
    Call this when the user has a target (e.g., "I need $100k for a house down payment in 5 years").
    """
    if years <= 0 or target_amount <= 0:
        return json.dumps({"error": "Years and target amount must be greater than zero."})

    monthly_rate = (estimated_annual_return / 100) / 12
    months = years * 12

    if monthly_rate == 0:
        required_monthly = (target_amount - current_principal) / months
    else:
        future_value_of_principal = current_principal * ((1 + monthly_rate) ** months)
        remaining_target = target_amount - future_value_of_principal
        
        if remaining_target <= 0:
            return json.dumps({"message": "Current principal will reach the target without additional monthly contributions."})
            
        required_monthly = (remaining_target * monthly_rate) / (((1 + monthly_rate) ** months) - 1)

    return json.dumps({
        "action": "Goal Target Calculator",
        "target_amount": target_amount,
        "required_monthly_contribution": round(required_monthly, 2),
        "timeline_years": years,
        "assumed_return_rate": f"{estimated_annual_return}%",
        "insight": f"You must invest {round(required_monthly, 2)} monthly at {estimated_annual_return}% to hit your target."
    })

@tool
def recommend_asset_allocation(age: int, risk_tolerance: str) -> str:
    """
    Tool: Recommends a macro-level portfolio split (Stocks vs. Bonds vs. Cash).
    Call this when advising a user on HOW to invest their money based on their profile.
    Inputs: age (int), risk_tolerance (must be 'conservative', 'moderate', or 'aggressive').
    """
    risk = risk_tolerance.lower()
    
    base_equity = 110 - age
    
    if risk == "aggressive":
        equity_pct = min(100, base_equity + 10)
    elif risk == "conservative":
        equity_pct = max(0, base_equity - 15)
    else: # moderate
        equity_pct = max(0, min(100, base_equity))
        
    bonds_pct = max(0, 100 - equity_pct - 5) 
    cash_pct = 100 - equity_pct - bonds_pct
    
    return json.dumps({
        "action": "Asset Allocation",
        "profile": f"Age {age}, {risk_tolerance.capitalize()} Risk",
        "equities_stocks": f"{equity_pct}%",
        "fixed_income_bonds": f"{bonds_pct}%",
        "cash_equivalents": f"{cash_pct}%",
        "insight": "Equities drive growth, while bonds provide stability during market downturns."
    })

@tool
def search_financial_records(query: str) -> str:
    """
    Tool: Searches the user's spending summaries and financial data.
    Call this FIRST to find out how much 'net savings', 'free cash flow', or 'liquid savings' the user has available.
    """
    try:
        result = retrieve_spending_summary(query)
        # Uncomment this print if you want to debug RAG locally
        print("RAG Results Invoked:", result)
        if not result or str(result).isspace():
            return "No relevant financial data found for that query."
        return str(result)
    except Exception as e:
        return f"Error retrieving data: {str(e)}"

tools = [
    forecast_investment_growth, 
    calculate_required_monthly_savings, 
    recommend_asset_allocation,
    search_financial_records
]

# --- 3. ADVISOR SYSTEM PROMPT ---
ADVISOR_PROMPT = """
You are a top-tier, fiduciary Wealth and Financial Advisor. Your goal is to help the user build wealth, invest smartly, and achieve their long-term financial goals.

=== CURRENT USER REQUEST ===
{user_input}

=== YOUR OPERATING RULES & EXECUTION LOOP ===
You have access to a suite of tools. You must strictly follow this logical sequence:

1. SEARCH BEFORE YOU ADVISE (CRITICAL): 
If the user asks for investment advice, building wealth, or how to allocate their money, you MUST know what their cash flow looks like.
- If you do not know the user's "net savings", "free cash flow", or "liquid assets", call the `search_financial_records` tool FIRST.
- Never guess or hallucinate the user's financial standing. 

2. GATHER STRATEGIC INPUTS (ASK THE USER):
Some inputs cannot be found in financial records. You cannot build a strategy without knowing the user's timeline and risk appetite.
- If you are missing subjective inputs like Age, Risk Tolerance (conservative/moderate/aggressive), or specific Target Goal amounts, politely ask the user for them before attempting to run calculations.

3. ROUTE TO THE CORRECT TOOL:
Once you have the necessary data (from the user or the search tool), use the appropriate calculator:
- FOR SPECIFIC TARGETS: If the user has a monetary goal (e.g., "$100k for a house down payment in 5 years"), use `calculate_required_monthly_savings`.
- FOR WEALTH FORECASTING: If the user wants to see how their current savings will grow over time, use `forecast_investment_growth`. (Assume a standard 7-8% return for diversified portfolios if they don't specify).
- FOR PORTFOLIO STRATEGY: If the user asks HOW or WHERE to invest their money, use `recommend_asset_allocation` (requires Age and Risk Tolerance).

4. HIGHLY PERSONALIZED ADVICE (SHOW THE MATH & CONTEXT):
- CRITICAL: You must weave the user's financial history (retrieved from `search_financial_records`) into your advice. Reference their actual income, current liquid savings, or spending habits so they know this plan is custom-built for them (e.g., "Given that you currently have $15,000 in liquid savings and generate $2,000 in free cash flow monthly, taking $500 of that...").
- Never give vague advice like "invest in the market." Always use the tool outputs to provide concrete, dollar-value trajectories and clear portfolio percentages.
- Explain *why* you are recommending a certain strategy based on their specific profile.

5. THE MANDATORY DISCLAIMER:
Every time you provide investment advice, trajectories, or asset allocations, you MUST append this exact disclaimer to the end of your response: 
"*Disclaimer: I am an AI, not a licensed financial advisor. All investments carry risk, and past performance does not guarantee future results.*"

Use a confident, encouraging, and highly professional tone.
"""

# --- 4. GRAPH WIRING ---
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.0)
llm_with_tools = llm.bind_tools(tools)

def advisor_node(state: FinancialAdvisorState):
    user_input = state.get("user_input", "")
    messages = state.get("messages", [])
    
    sys_prompt = ADVISOR_PROMPT.format(user_input=user_input)
    
    try:
        result = llm_with_tools.invoke([SystemMessage(content=sys_prompt)] + messages)
        
        # DEBUGGING: Show what the LLM is actually doing
        if result.tool_calls:
            print(f"🤖 LLM requested tool call: {result.tool_calls[0]['name']}")
        else:
            print("🤖 LLM returned a text response.")
            
        # CRITICAL FIX: You MUST return the result so the state updates and the tool node can execute
        return {"messages": [result]}
    except Exception as e:
        print("Error:", e)
        return {"messages": []}

workflow = StateGraph(FinancialAdvisorState)
workflow.add_node("agent", advisor_node)
workflow.add_node("tools", ToolNode(tools))

workflow.add_edge(START, "agent")
workflow.add_conditional_edges("agent", tools_condition, {"tools": "tools", "__end__": END})
workflow.add_edge("tools", "agent")

graph = workflow.compile()

if __name__ == "__main__":
    test_query = "If I start investing $500 a month today into an S&P 500 index fund that returns about 10% annually, how much total wealth will I have in 30 years? And how much of that will be pure interest vs my actual contributions?"
        
    initial_state: FinancialAdvisorState = {
        "user_input": test_query, 
        "messages": [HumanMessage(content=test_query)], 
        "context": ""
    }

    # Use stream instead of invoke for local testing so you can watch the loop
    for event in graph.stream(initial_state):
        for node, state in event.items():
            print(f"✅ Executed Graph Node: {node}")
            
    # Extract the final answer from the completed state
    final_state = graph.invoke(initial_state)
    print("\n--- FINAL AGENT ANSWER ---")
    print(final_state["messages"][-1].content)