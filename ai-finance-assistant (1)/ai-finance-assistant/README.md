# AI Finance Assistant

Paste your bank SMS and get your spending sorted into categories, charted, and forecast for next month.
Full stack: FastAPI + SQLAlchemy backend, scikit-learn and statsmodels for the ML, and a plain HTML/CSS/JavaScript frontend.

![Dashboard](assets/dashboard.png)

## What it does

- **Parses real-world bank SMS** (HDFC/ICICI/SBI-style UPI, card, ATM and NEFT/IMPS messages) into amount, debit or credit,
  method, merchant, account digits, balance and date. OTPs and promotional messages are rejected with a reason.
- **Categorizes spending** (Food, Groceries, Travel, Fuel, Bills, EMI and so on) with a TF-IDF + logistic regression model.
  Money in is always "Income". If the model isn't confident it says **Other** instead of guessing.
- **Learns from your corrections:** change a category in the table, click *retrain*, and your fixes get extra weight.
- **Forecasts next month's spending** from your own history. It backtests ARIMA(1,1,1) against a simple 3-month average
  on your last 3 months and uses whichever has the lower error. With fewer than 3 full months of data it tells you
  it can't forecast yet.
- **Dashboard:** summary cards, income vs spending by month, spending by category, search and filters, CSV export.
- **De-duplicates** the same SMS if you paste it twice.

## Run it

```bash
python3 -m venv .venv && source .venv/bin/activate      # needed on Ubuntu/Debian (PEP 668)
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000                # http://localhost:8000   (API docs: /docs)
```
Click **Load demo data** to see it with 12 months of realistic transactions, or paste `sample_data/sample_sms.txt` (113 made-up SMS) into the box and click **Import all**. The first start trains the categorizer (about a second).

Or with Docker (your data persists in a volume):
```bash
docker compose up --build
```

Tests: `pytest -q`

## How it works

```
 SMS text ──► parser (regex, pure functions) ──► categorizer (TF-IDF + LogisticRegression) ──► SQLAlchemy / SQLite
                                                                                                   │
 browser (HTML/CSS/JS) ◄──── JSON API (FastAPI) ◄── summary (monthly + category totals) ◄──────────┤
                                                 ◄── forecast (ARIMA vs 3-month average, backtested) ◄┘
```

| Part | File | Notes |
|---|---|---|
| SMS parser | `app/services/parser.py` | Skips balance and card-limit amounts, first direction word wins ("debited ... and credited to X" is a debit). |
| Categorizer | `app/services/categorizer.py` | Digits are masked before training; confidence below 0.45 becomes "Other". |
| Training data | `app/ml/data_gen.py` | Synthetic, see limitations. |
| Forecast | `app/services/forecast.py` | Drops the unfinished current month and fills empty months with zero. |
| API | `app/routers/api.py` | |
| Frontend | `app/static/` | No framework and no libraries; charts are plain SVG. User text is rendered with `textContent`, never `innerHTML`. |

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/sms/preview` | Parse and categorize without saving |
| POST | `/api/sms` | Save one SMS (201, or 200 if it is a duplicate; 422 if it is not a transaction) |
| POST | `/api/sms/bulk` | Save many; returns counts |
| GET | `/api/transactions` | Filters: `txn_type`, `category`, `q`, `limit`, `offset` |
| PATCH / DELETE | `/api/transactions/{id}` | Fix a category / delete |
| GET | `/api/summary?months=12` | Totals, by month, by category, top merchants |
| GET | `/api/forecast` | Next month's spending with a range, method and backtest |
| POST | `/api/model/retrain` | Retrain using your corrections |
| POST | `/api/demo/seed`, `/api/demo/reset` | Demo data / clear everything |
| GET | `/api/export.csv` | Download your data |

## Limitations (read this before trusting the numbers)

- **The training data is synthetic.** Real bank SMS are private, so the categorizer is trained on messages generated from
  realistic templates. Its reported held-out accuracy (about 100%) is therefore **optimistic**. The more honest check is
  `tests/test_categorizer.py`, which uses hand-written messages from merchants the model never saw. Real-world accuracy
  will be lower, which is exactly why correcting categories and retraining exists.
- **Regex parsing covers common formats, not every bank.** An unrecognised format is rejected with a reason, not guessed at.
- **The forecast is a rough guide.** With 12 months of history, one-step-ahead errors of several thousand rupees are normal.
- **Single user, no login.** It is meant to run on your own machine; SMS text never leaves it. Multi-user support would
  need authentication and per-user data first.
- `create_all` creates the tables on startup; Alembic migrations would be the next step for a long-lived deployment.

## Ideas to extend
- Real data import: Android SMS export or a bank statement CSV
- Per-category budgets with alerts
- Forecast per category, and recurring-payment (subscription) detection
- Authentication and a Postgres option
