import io

from sqlalchemy import select

from app.models import Transaction
from tests.conftest import SALARY, SWIGGY


def test_preview_does_not_save(client, db):
    r = client.post("/api/sms/preview", json={"text": SWIGGY}).json()
    assert r["is_transaction"] and r["amount"] == 649.0 and r["category"] == "Food & Dining"
    assert db.scalars(select(Transaction)).first() is None


def test_save_then_duplicate(client):
    first = client.post("/api/sms", json={"text": SWIGGY})
    assert first.status_code == 201 and first.json()["merchant"] == "Swiggy"
    again = client.post("/api/sms", json={"text": "  " + SWIGGY.lower() + "  "})  # same SMS, different spacing/case
    assert again.status_code == 200 and again.json()["id"] == first.json()["id"]
    assert len(client.get("/api/transactions").json()) == 1


def test_otp_is_rejected(client):
    r = client.post("/api/sms", json={"text": "Your OTP is 123456. Do not share."})
    assert r.status_code == 422 and "OTP" in r.json()["detail"]


def test_bulk_counts(client):
    r = client.post("/api/sms/bulk", json={"messages": [SWIGGY, SWIGGY, SALARY, "Get 50% off!"]}).json()
    assert (r["saved"], r["duplicate"], r["skipped"]) == (2, 1, 1)


def test_fix_category_validates_and_marks_user_corrected(client):
    tid = client.post("/api/sms", json={"text": SWIGGY}).json()["id"]
    assert client.patch(f"/api/transactions/{tid}", json={"category": "Nonsense"}).status_code == 422
    assert client.patch("/api/transactions/9999", json={"category": "Travel"}).status_code == 404
    r = client.patch(f"/api/transactions/{tid}", json={"category": "Travel"}).json()
    assert r["category"] == "Travel" and r["user_corrected"] is True


def test_delete(client):
    tid = client.post("/api/sms", json={"text": SWIGGY}).json()["id"]
    assert client.delete(f"/api/transactions/{tid}").status_code == 204
    assert client.delete(f"/api/transactions/{tid}").status_code == 404


def test_filters(client):
    client.post("/api/sms/bulk", json={"messages": [SWIGGY, SALARY]})
    assert [t["txn_type"] for t in client.get("/api/transactions?txn_type=credit").json()] == ["credit"]
    assert len(client.get("/api/transactions?q=swig").json()) == 1
    assert client.get("/api/transactions?category=Income").json()[0]["amount"] == 62000.0
    assert client.get("/api/transactions?txn_type=bogus").status_code == 422


def test_summary_and_empty_forecast(client):
    client.post("/api/sms/bulk", json={"messages": [SWIGGY, SALARY]})
    s = client.get("/api/summary?months=24").json()
    assert (s["income"], s["expense"], s["net"]) == (62000.0, 649.0, 61351.0)
    assert s["by_category"][0]["category"] == "Food & Dining"
    assert client.get("/api/forecast").json()["available"] is False


def test_demo_data_gives_a_real_forecast_and_reset_clears_it(client):
    assert client.post("/api/demo/seed").json()["saved"] > 300
    f = client.get("/api/forecast").json()
    assert f["available"] and f["months_of_history"] >= 11 and f["low"] <= f["predicted"] <= f["high"]
    client.post("/api/demo/reset")
    assert client.get("/api/transactions").json() == []


def test_retrain_uses_only_the_users_corrections(client):
    tid = client.post("/api/sms", json={"text": SWIGGY}).json()["id"]
    client.patch(f"/api/transactions/{tid}", json={"category": "Groceries"})
    r = client.post("/api/model/retrain").json()
    assert r["user_corrections_used"] == 1 and r["holdout_accuracy"] > 0.9


def test_export_csv(client):
    client.post("/api/sms", json={"text": SWIGGY})
    r = client.get("/api/export.csv")
    assert r.headers["content-type"].startswith("text/csv")
    lines = r.text.strip().splitlines()
    assert lines[0] == "date,type,amount,merchant,category,method" and "Swiggy" in lines[1]


def test_frontend_is_served_and_never_uses_innerhtml(client):
    assert "AI Finance Assistant" in client.get("/").text
    js = client.get("/static/app.js").text
    assert "innerHTML" not in js  # SMS text and merchant names are user data
