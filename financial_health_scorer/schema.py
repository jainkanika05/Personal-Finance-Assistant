from typing import Optional
from pydantic import BaseModel, Field

class FinancialDataExtraction(BaseModel):
    monthly_gross_income: Optional[float] = Field(
        default=None, 
        description="Total monthly income before taxes. If given annually, divide by 12."
    )
    monthly_net_income: Optional[float] = Field(
        default=None, 
        description="Take-home monthly income after taxes."
    )
    monthly_debt_payments: Optional[float] = Field(
        default=None, 
        description="Total monthly payments for debts (credit cards, loans, mortgages)."
    )
    monthly_essential_expenses: Optional[float] = Field(
        default=None, 
        description="Monthly cost of needs (rent, groceries, utilities)."
    )
    monthly_total_expenses: Optional[float] = Field(
        default=None, 
        description="Total monthly spending including discretionary spending."
    )
    liquid_savings: Optional[float] = Field(
        default=None, 
        description="Total easily accessible cash savings (checking, savings, emergency funds)."
    )