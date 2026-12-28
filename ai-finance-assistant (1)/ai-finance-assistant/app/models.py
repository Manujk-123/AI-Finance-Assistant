import datetime as dt

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    raw_text: Mapped[str] = mapped_column(Text)
    # Same SMS pasted twice should not be counted twice.
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True, index=True)

    amount: Mapped[float] = mapped_column(Float)
    txn_type: Mapped[str] = mapped_column(String(10), index=True)  # debit | credit
    method: Mapped[str] = mapped_column(String(20))  # upi | card | atm | netbanking | other
    merchant: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    account_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    balance: Mapped[float | None] = mapped_column(Float, nullable=True)

    occurred_at: Mapped[dt.datetime] = mapped_column(DateTime, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=lambda: dt.datetime.now(dt.timezone.utc).replace(tzinfo=None))
    # The user fixed the category by hand: these rows are the best training data we have.
    user_corrected: Mapped[bool] = mapped_column(Boolean, default=False)
