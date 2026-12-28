import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.ml.data_gen import CATEGORIES
from app.models import Transaction
from app.schemas import BulkIn, CategoryPatch, SMSIn, TransactionOut
from app.services import analytics, categorizer, demo, forecast, ingest

router = APIRouter(prefix="/api")
ALL_CATEGORIES = [*CATEGORIES, "Other", "Income"]


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/categories")
def categories():
    return ALL_CATEGORIES


@router.post("/sms/preview")
def preview_sms(body: SMSIn):
    """Parse and categorize without saving, so the user can check it first."""
    return ingest.preview(body.text, body.received_at)


@router.post("/sms", response_model=TransactionOut, status_code=201)
def add_sms(body: SMSIn, response: Response, db: Session = Depends(get_db)):
    status, result = ingest.save(db, body.text, body.received_at)
    if status == "skipped":
        raise HTTPException(422, f"Not a bank transaction: {result['reason']}")
    if status == "duplicate":
        response.status_code = 200
    return result


@router.post("/sms/bulk")
def add_bulk(body: BulkIn, db: Session = Depends(get_db)):
    counts = {"saved": 0, "duplicate": 0, "skipped": 0}
    skipped: list[str] = []
    for text in body.messages:
        status, _ = ingest.save(db, text)
        counts[status] += 1
        if status == "skipped" and len(skipped) < 5:
            skipped.append(text[:80])
    return {**counts, "skipped_examples": skipped}


@router.get("/transactions", response_model=list[TransactionOut])
def list_transactions(
    txn_type: str | None = Query(None, pattern="^(debit|credit)$"),
    category: str | None = None,
    q: str | None = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(Transaction).order_by(Transaction.occurred_at.desc(), Transaction.id.desc())
    if txn_type:
        stmt = stmt.where(Transaction.txn_type == txn_type)
    if category:
        stmt = stmt.where(Transaction.category == category)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(func.coalesce(Transaction.merchant, "")).like(like) | func.lower(Transaction.raw_text).like(like))
    return list(db.scalars(stmt.limit(limit).offset(offset)))


@router.patch("/transactions/{txn_id}", response_model=TransactionOut)
def fix_category(txn_id: int, body: CategoryPatch, db: Session = Depends(get_db)):
    if body.category not in ALL_CATEGORIES:
        raise HTTPException(422, "unknown category")
    t = db.get(Transaction, txn_id)
    if not t:
        raise HTTPException(404, "transaction not found")
    t.category, t.user_corrected, t.confidence = body.category, True, None
    db.commit()
    return t


@router.delete("/transactions/{txn_id}", status_code=204)
def delete_transaction(txn_id: int, db: Session = Depends(get_db)):
    t = db.get(Transaction, txn_id)
    if not t:
        raise HTTPException(404, "transaction not found")
    db.delete(t)
    db.commit()


@router.get("/summary")
def summary(months: int = Query(12, ge=1, le=36), db: Session = Depends(get_db)):
    return analytics.summarise(list(db.scalars(select(Transaction))), months)


@router.get("/forecast")
def get_forecast(db: Session = Depends(get_db)):
    rows = db.execute(select(Transaction.occurred_at, Transaction.amount).where(Transaction.txn_type == "debit")).all()
    return forecast.forecast_next_month(forecast.monthly_expenses([(r[0], r[1]) for r in rows]))


@router.post("/model/retrain")
def retrain(db: Session = Depends(get_db)):
    """Retrain the categorizer, giving extra weight to categories the user corrected by hand."""
    fixed = db.execute(select(Transaction.raw_text, Transaction.category).where(Transaction.user_corrected.is_(True), Transaction.txn_type == "debit")).all()
    return categorizer.train([(r[0], r[1]) for r in fixed])


@router.post("/demo/seed")
def seed_demo(db: Session = Depends(get_db)):
    return {"saved": demo.seed(db)}


@router.post("/demo/reset", status_code=204)
def reset(db: Session = Depends(get_db)):
    db.execute(delete(Transaction))
    db.commit()


@router.get("/export.csv")
def export_csv(db: Session = Depends(get_db)):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["date", "type", "amount", "merchant", "category", "method"])
    for t in db.scalars(select(Transaction).order_by(Transaction.occurred_at)):
        w.writerow([t.occurred_at.date(), t.txn_type, t.amount, t.merchant or "", t.category, t.method])
    return Response(buf.getvalue(), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=transactions.csv"})
