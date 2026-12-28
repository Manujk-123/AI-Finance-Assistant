import datetime as dt

import pandas as pd

from app.services.forecast import forecast_next_month, monthly_expenses

TODAY = dt.date(2026, 12, 15)


def rows(month_amounts):  # [(year, month, amount)]
    return [(dt.datetime(y, m, 10), a) for y, m, a in month_amounts]


def test_current_unfinished_month_is_excluded():
    s = monthly_expenses(rows([(2026, 10, 100), (2026, 11, 200), (2026, 12, 50)]), TODAY)
    assert list(s.values) == [100, 200] and s.index[-1] == pd.Timestamp(2026, 11, 1)


def test_empty_months_in_the_middle_count_as_zero_spending():
    s = monthly_expenses(rows([(2026, 8, 100), (2026, 11, 200)]), TODAY)
    assert list(s.values) == [100, 0, 0, 200]


def test_not_enough_history_is_reported_not_guessed():
    f = forecast_next_month(monthly_expenses(rows([(2026, 10, 100), (2026, 11, 200)]), TODAY))
    assert f["available"] is False and "3 full months" in f["reason"]


def test_short_history_uses_the_three_month_average():
    f = forecast_next_month(monthly_expenses(rows([(2026, 8, 90), (2026, 9, 100), (2026, 10, 110), (2026, 11, 120)]), TODAY))
    assert f["method"] == "3-month average" and f["predicted"] == 110.0
    assert f["for_month"] == "2026-12-01" and f["low"] <= f["predicted"] <= f["high"]


def test_long_history_forecast_is_sane_and_reports_a_backtest():
    data = [(2025 + (m - 1) // 12, (m - 1) % 12 + 1, 40000 + 600 * m + (1500 if m % 2 else -1500)) for m in range(1, 13)]
    series = monthly_expenses(rows([d for d in data if (d[0], d[1]) < (2026, 12)]), TODAY)
    f = forecast_next_month(series)
    assert f["available"] and 30000 < f["predicted"] < 60000
    assert f["low"] <= f["predicted"] <= f["high"] and f["low"] >= 0
    assert set(f["backtest"]) == {"arima_mae", "average_mae"}
