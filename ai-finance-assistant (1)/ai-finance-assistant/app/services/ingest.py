"""Shared by the API and the demo seeder: parse -> categorize -> save (skipping duplicates)."""
import datetime as dt
import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Transaction
from app.services.categorizer import categorize
from app.services.parser import Parsed, parse_sms


def fingerprint(text: str, when: dt.datetime) -> str:
    return hashlib.sha256((" ".join(text.split()).lower() + when.date().isoformat()).encode()).hexdigest()


def preview(text: str, received_at: dt.datetime | None = None) -> dict:
    p: Parsed = parse_sms(text)
    if not p.is_transaction:
        return {"is_transaction": False, "reason": p.reason}
    category, conf = categorize(text, p.txn_type, p.method)
    return {
        "is_transaction": True, "amount": p.amount, "txn_type": p.txn_type, "method": p.method,
        "merchant": p.merchant, "account_last4": p.account_last4, "balance": p.balance,
        "occurred_at": (p.occurred_at or received_at or dt.datetime.now()).replace(microsecond=0),
        "date_from_sms": p.occurred_at is not None,
        "category": category, "confidence": None if conf is None else round(conf, 3),
    }


def save(db: Session, text: str, received_at: dt.datetime | None = None) -> tuple[str, Transaction | dict]:
    """Returns ('saved'|'duplicate'|'skipped', transaction or reason)."""
    pv = preview(text, received_at)
    if not pv["is_transaction"]:
        return "skipped", pv
    fp = fingerprint(text, pv["occurred_at"])
    existing = db.scalar(select(Transaction).where(Transaction.fingerprint == fp))
    if existing:
        return "duplicate", existing
    t = Transaction(
        raw_text=" ".join(text.split()), fingerprint=fp, amount=pv["amount"], txn_type=pv["txn_type"],
        method=pv["method"], merchant=pv["merchant"], category=pv["category"], confidence=pv["confidence"],
        account_last4=pv["account_last4"], balance=pv["balance"], occurred_at=pv["occurred_at"],
    )
    db.add(t)
    db.commit()
    return "saved", t
