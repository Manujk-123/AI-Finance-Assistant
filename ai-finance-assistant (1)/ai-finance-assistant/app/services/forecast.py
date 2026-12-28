"""Next-month spending forecast from the user's own history (ARIMA, with an honest fallback)."""
import datetime as dt
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA

MIN_ARIMA_MONTHS = 8   # ARIMA on fewer points is mostly noise
MIN_ANY_MONTHS = 3


def monthly_expenses(rows: list[tuple[dt.datetime, float]], today: dt.date | None = None) -> pd.Series:
    """Debit totals per calendar month, dropping the current (unfinished) month and filling empty months with 0."""
    today = today or dt.date.today()
    totals: dict[pd.Timestamp, float] = defaultdict(float)
    for when, amount in rows:
        totals[pd.Timestamp(when.year, when.month, 1)] += amount
    if not totals:
        return pd.Series(dtype=float)
    s = pd.Series(totals).sort_index()
    s = s[s.index < pd.Timestamp(today.year, today.month, 1)]
    if s.empty:
        return s
    full = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    return s.reindex(full, fill_value=0.0)


def _arima_one_step(history: pd.Series) -> tuple[float, tuple[float, float]]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = ARIMA(history.values, order=(1, 1, 1)).fit()
        fc = res.get_forecast(1)
        mean = float(np.asarray(fc.predicted_mean)[0])
        lo, hi = np.asarray(fc.conf_int(alpha=0.2))[0]  # 80% interval
    return mean, (float(lo), float(hi))


def forecast_next_month(series: pd.Series) -> dict:
    n = len(series)
    if n < MIN_ANY_MONTHS:
        return {"available": False, "months_of_history": n,
                "reason": f"Need at least {MIN_ANY_MONTHS} full months of spending; you have {n}."}

    next_month = (series.index[-1] + pd.offsets.MonthBegin(1)).date()
    out = {"available": True, "months_of_history": n, "for_month": next_month.isoformat()}

    recent = series.iloc[-3:]
    avg = float(recent.mean())
    spread = float(recent.std(ddof=0))
    out.update(method="3-month average", predicted=avg, low=max(avg - spread, 0.0), high=avg + spread)

    if n >= MIN_ARIMA_MONTHS:
        try:
            mean, (lo, hi) = _arima_one_step(series)
            # Backtest both methods on the last 3 months (one step ahead each time) and keep the better one.
            arima_err, avg_err = [], []
            for i in range(n - 3, n):
                pred, _ = _arima_one_step(series.iloc[:i])
                arima_err.append(abs(pred - series.iloc[i]))
                avg_err.append(abs(series.iloc[max(0, i - 3):i].mean() - series.iloc[i]))
            arima_mae, avg_mae = float(np.mean(arima_err)), float(np.mean(avg_err))
            out["backtest"] = {"arima_mae": round(arima_mae, 2), "average_mae": round(avg_mae, 2)}
            if arima_mae < avg_mae:
                out.update(method="ARIMA(1,1,1)", predicted=max(mean, 0.0), low=max(lo, 0.0), high=max(hi, 0.0))
        except Exception:  # ARIMA can fail to converge on odd data: keep the simple average
            pass
    return out
