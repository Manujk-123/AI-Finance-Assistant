"""Realistic demo data so the dashboard is not empty: ~12 months of SMS with a mild upward spending trend."""
import datetime as dt
import random

from sqlalchemy.orm import Session

from app.ml.data_gen import MERCHANTS
from app.services.ingest import save

_WEIGHTS = {  # how often each category appears in a month, and a typical amount range
    "Food & Dining": (14, 150, 700), "Groceries": (6, 300, 2200), "Shopping": (3, 400, 5000),
    "Travel": (8, 60, 1800), "Bills & Utilities": (3, 300, 1500), "Entertainment": (2, 150, 900),
    "Health": (2, 200, 1800), "Fuel": (3, 500, 2000), "Transfers": (4, 200, 3000), "EMI & Loans": (1, 12900, 12900),
}


def seed(db: Session, months: int = 12, seed_value: int = 11, today: dt.date | None = None) -> int:
    rng = random.Random(seed_value)
    today = today or dt.date.today()
    first = dt.date(today.year, today.month, 1)
    for _ in range(months):
        first = (first - dt.timedelta(days=1)).replace(day=1)
    saved, month_start, i = 0, first, 0
    while month_start <= today:
        growth = 1 + 0.025 * i  # spending creeps up so a forecast has a trend to find
        next_start = (month_start.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
        last_day = min((next_start - dt.timedelta(days=1)), today - dt.timedelta(days=1))
        span = (last_day - month_start).days + 1
        if span >= 1:
            msgs = [(month_start.replace(day=min(1, 28)), f"Rs {55000 + 1500 * (i % 3):,}.00 credited to your a/c XX4821 on {month_start:%d-%m-%Y} - SALARY ACME TECH. Avl bal Rs 71,204.50")]
            if i % 4 == 2:
                msgs.append((month_start + dt.timedelta(days=min(9, span - 1)), f"Rs 1,250.00 received in a/c XX4821 on {(month_start + dt.timedelta(days=min(9, span - 1))):%d-%m-%Y} from Rohit via UPI. Ref 4019"))
            full = span >= 27
            for cat, (n, lo, hi) in _WEIGHTS.items():
                count = max(1, round(n * (1 if full else span / 30)))
                for _ in range(count):
                    day = month_start + dt.timedelta(days=rng.randrange(span))
                    amt = round(rng.uniform(lo, hi) * 0.62 * (growth if cat != "EMI & Loans" else 1), 2)
                    name = rng.choice(MERCHANTS[cat])
                    d = f"{day:%d-%m-%Y}"
                    if cat in ("Shopping", "Fuel", "Groceries", "Entertainment") and rng.random() < 0.6:
                        text = f"INR {amt:,.2f} spent on HDFC Bank Card XX9876 at {name} on {d}. Avl Lmt: Rs 82,500"
                    else:
                        vpa = name.lower().replace(" ", ".") + "@" + rng.choice(["okhdfcbank", "ybl", "paytm"])
                        text = f"Rs.{amt:,.2f} debited from A/c XX4821 on {d} to VPA {vpa} (UPI Ref {rng.randint(10**9, 10**10)}). -HDFC Bank"
                    msgs.append((day, text))
            if full:
                day = month_start + dt.timedelta(days=rng.randrange(span))
                msgs.append((day, f"Dear Customer, Rs.{rng.choice([2000, 3000, 5000])}.00 withdrawn from ATM XX4821 on {day:%d-%m-%Y}. Avl Bal Rs.18,400.00"))
            for _, text in msgs:
                status, _ = save(db, text)
                saved += status == "saved"
        month_start, i = next_start, i + 1
    return saved
