"""Turn an Indian bank/UPI SMS into structured fields. Pure functions, no I/O: easy to test."""
import datetime as dt
import re
from dataclasses import dataclass

MONEY = r"(?:rs\.?|inr|₹)\s*([\d,]+(?:\.\d{1,2})?)"
_MONEY_RE = re.compile(MONEY, re.I)
_BAL_RE = re.compile(r"(?:avl\.?|available|closing|total)?\s*(?:bal(?:ance)?|bal\.)\s*(?:is|:)?\s*" + MONEY, re.I)
_ACCT_RE = re.compile(r"(?:a/c|ac|acct|account|card)\s*(?:no\.?)?\s*(?:ending)?\s*[xX*]*\s*(\d{3,4})\b", re.I)
_VPA_RE = re.compile(r"\b([\w.\-]{2,})@([a-z]{2,})\b", re.I)

DEBIT_WORDS = r"debited|spent|withdrawn|paid|sent|purchase[d]?|deducted|debit"
CREDIT_WORDS = r"credited|received|deposited|refund(?:ed)?|credit"
_DIR_RE = re.compile(rf"\b({DEBIT_WORDS}|{CREDIT_WORDS})\b", re.I)

_NOT_A_TXN = re.compile(r"\b(otp|one time password|verification code|do not share|login)\b", re.I)

_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4}|\d{2})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})[-\s]([A-Za-z]{3})[a-z]*[-\s,]*(\d{4}|\d{2})\b"), "dMy"),
]


@dataclass
class Parsed:
    is_transaction: bool
    amount: float | None = None
    txn_type: str | None = None  # debit | credit
    method: str = "other"
    merchant: str | None = None
    account_last4: str | None = None
    balance: float | None = None
    occurred_at: dt.datetime | None = None
    reason: str | None = None  # why it is not a transaction


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def _amount(text: str) -> float | None:
    """First money value that is NOT the balance or a card limit."""
    for m in _MONEY_RE.finditer(text):
        before = text[max(0, m.start() - 14): m.start()].lower()
        if re.search(r"bal|lmt|limit|avl", before):
            continue
        return _num(m.group(1))
    return None


def _direction(text: str) -> str | None:
    m = _DIR_RE.search(text)  # first one wins: "debited from you and credited to Zomato" is a debit
    if not m:
        return None
    return "debit" if re.fullmatch(DEBIT_WORDS, m.group(1), re.I) else "credit"


def _method(text: str) -> str:
    t = text.lower()
    if "atm" in t or "cash withdrawn" in t:
        return "atm"
    if re.search(r"\b(upi|vpa)\b", t) or _VPA_RE.search(text):
        return "upi"
    if re.search(r"\b(neft|imps|rtgs|net ?banking)\b", t):
        return "netbanking"
    if re.search(r"\b(card|pos)\b", t):
        return "card"
    return "other"


def _clean_name(name: str) -> str:
    name = re.sub(r"[._\-]+", " ", name).strip()
    name = re.sub(r"\d+", "", name).strip()
    return name.title() if name else ""


def _merchant(text: str, method: str, direction: str = "debit") -> str | None:
    if method == "atm":
        return "ATM"
    # Money out: the payee follows "to / at / towards / for". Money in: the sender follows "from / by".
    # Never "from" on a debit: that is YOUR bank ("Sent Rs 250 from Kotak Bank AC X1 to Ramesh").
    words = r"to|at|towards|for" if direction == "debit" else r"from|by"
    vpa = _VPA_RE.search(text)
    if vpa:
        handle = vpa.group(1)
        if re.match(r"paytm\.?qr|paytmqr", handle, re.I):
            return "Paytm QR"
        name = _clean_name(handle)
        if len(name) >= 3:  # "q123456@ybl" or "9876543210@ybl" tell us nothing: look in the sentence instead
            return name
    m = re.search(rf"\b(?:{words})\s+([A-Za-z][A-Za-z0-9 &'.\-]{{1,40}}?)(?=\s+(?:on|ref|via|using|a/c|ac|upi|avl|bal)\b|[.,;(]|$)", text, re.I)
    if m:
        name = m.group(1).strip()
        if not re.match(r"(?:your|you|a|an|the|rs|inr|a/c|ac|account|card)\b", name, re.I):
            return _clean_name(name) or None
    return None


def _date(text: str) -> dt.datetime | None:
    for rx, kind in _DATE_PATTERNS:
        m = rx.search(text)
        if not m:
            continue
        try:
            if kind == "ymd":
                y, mo, d = int(m[1]), int(m[2]), int(m[3])
            elif kind == "dmy":
                d, mo, y = int(m[1]), int(m[2]), int(m[3])
            else:
                d, mo, y = int(m[1]), _MONTHS.get(m[2].lower()[:3], 0), int(m[3])
            if y < 100:
                y += 2000
            return dt.datetime(y, mo, d)
        except ValueError:
            continue
    return None


def parse_sms(text: str) -> Parsed:
    text = " ".join(text.split())
    if not text:
        return Parsed(False, reason="empty message")
    if _NOT_A_TXN.search(text):
        return Parsed(False, reason="looks like an OTP / login message")
    amount, direction = _amount(text), _direction(text)
    if amount is None:
        return Parsed(False, reason="no amount found")
    if direction is None:
        return Parsed(False, reason="could not tell if money went out or came in")

    method = _method(text)
    acct = _ACCT_RE.search(text)
    bal = _BAL_RE.search(text)
    return Parsed(
        is_transaction=True,
        amount=amount,
        txn_type=direction,
        method=method,
        merchant=_merchant(text, method, direction),
        account_last4=acct.group(1)[-4:] if acct else None,
        balance=_num(bal.group(1)) if bal else None,
        occurred_at=_date(text),
    )
