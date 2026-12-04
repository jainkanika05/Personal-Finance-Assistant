from datetime import datetime
from typing import Optional
from datetime import date, datetime
from pydantic import BaseModel, Field


class Transaction(BaseModel):
    amount: Optional[float] = Field(
        default=None,
        description="Transaction amount"
    )

    currency: Optional[str] = Field(
        default="INR",
        description="Currency code"
    )

    merchant: Optional[str] = None

    category: Optional[str] = None

    payment_mode: Optional[str] = None

    transaction_type: Optional[str] = Field(
        default=None,
        description="Expense or Income"
    )

    date: datetime = Field(default_factory=datetime.now)

    notes: Optional[str] = None