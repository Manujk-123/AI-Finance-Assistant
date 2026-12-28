import datetime as dt
from collections import defaultdict

from app.models import Transaction


def summarise(txns: list[Transaction], months: int = 12, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    first = dt.date(today.year, today.month, 1)
    for _ in range(months - 1):
        first = (first - dt.timedelta(days=1)).replace(day=1)
    window = [t for t in txns if t.occurred_at.date() >= first]

    by_month: dict[str, dict[str, float]] = {}
    cur = first
    while cur <= today:
        by_month[cur.strftime("%Y-%m")] = {"income": 0.0, "expense": 0.0}
        cur = (cur.replace(day=28) + dt.timedelta(days=4)).replace(day=1)

    cat_total: dict[str, float] = defaultdict(float)
    cat_count: dict[str, int] = defaultdict(int)
    merch_total: dict[str, float] = defaultdict(float)
    income = expense = 0.0
    for t in window:
        key = t.occurred_at.strftime("%Y-%m")
        if t.txn_type == "credit":
            income += t.amount
            by_month.setdefault(key, {"income": 0.0, "expense": 0.0})["income"] += t.amount
        else:
            expense += t.amount
            by_month.setdefault(key, {"income": 0.0, "expense": 0.0})["expense"] += t.amount
            cat_total[t.category] += t.amount
            cat_count[t.category] += 1
            if t.merchant:
                merch_total[t.merchant] += t.amount

    cats = [{"category": c, "total": round(v, 2), "count": cat_count[c], "share": round(v / expense, 4) if expense else 0}
            for c, v in sorted(cat_total.items(), key=lambda kv: -kv[1])]
    return {
        "months": months,
        "income": round(income, 2),
        "expense": round(expense, 2),
        "net": round(income - expense, 2),
        "transactions": len(window),
        "by_month": [{"month": m, **{k: round(v, 2) for k, v in d.items()}} for m, d in sorted(by_month.items())],
        "by_category": cats,
        "top_merchants": [{"merchant": m, "total": round(v, 2)} for m, v in sorted(merch_total.items(), key=lambda kv: -kv[1])[:5]],
    }
