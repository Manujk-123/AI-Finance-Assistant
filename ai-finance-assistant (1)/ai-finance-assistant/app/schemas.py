import datetime as dt

from pydantic import BaseModel, ConfigDict, Field


class SMSIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    received_at: dt.datetime | None = None  # used only when the SMS itself has no date


class BulkIn(BaseModel):
    messages: list[str] = Field(min_length=1, max_length=500)


class CategoryPatch(BaseModel):
    category: str = Field(min_length=1, max_length=40)


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    txn_type: str
    method: str
    merchant: str | None
    category: str
    confidence: float | None
    account_last4: str | None
    balance: float | None
    occurred_at: dt.datetime
    user_corrected: bool
    raw_text: str
