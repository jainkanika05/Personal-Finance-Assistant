from pydantic import BaseModel, Field, ConfigDict

class BudgetSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user_net_income: float = Field(..., description="User's net income")
    user_fixed_expenses: float = Field(..., description="User's fixed expenses")
    user_variable_expenses: float = Field(..., description="User's variable expenses")
    user_financial_goals: float = Field(..., description="User's financial goals")
    adjustments: str = Field(..., description="Specific adjustments based on user's spending behavior")