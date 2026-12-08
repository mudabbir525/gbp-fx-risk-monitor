"""Builds the JSON response for the dashboard from raw rate series."""
from __future__ import annotations

import csv
import io
from datetime import date
from typing import Optional

from . import core, data

MAX_DAYS = 1100
MIN_DAYS = 60


class BadRequest(ValueError):
    pass


def parse_params(query: dict[str, list[str]]) -> tuple[int, list[str]]:
    try:
        days = int(query.get("days", ["365"])[0])
    except ValueError:
        raise BadRequest("days must be a whole number")
    if not MIN_DAYS <= days <= MAX_DAYS:
        raise BadRequest(f"days must be between {MIN_DAYS} and {MAX_DAYS}")
    raw = query.get("symbols", [",".join(data.SUPPORTED[:3])])[0]
    symbols = [s.strip().upper() for s in raw.split(",") if s.strip()]
    if not symbols:
        raise BadRequest("at least one currency is required")
    unknown = [s for s in symbols if s not in data.SUPPORTED]
    if unknown:
        raise BadRequest(f"unsupported currency: {', '.join(unknown)}. Supported: {', '.join(data.SUPPORTED)}")
    seen = []
    for s in symbols:
        if s not in seen:
            seen.append(s)
    return days, seen


def build_response(days: int, symbols: list[str], today: Optional[date] = None, fetcher=data.fetch_timeseries) -> dict:
    source, as_of, dates, series = data.get_rates(days, symbols, today=today, fetcher=fetcher)
    if len(dates) < 30:
        raise BadRequest("not enough data for the selected range")
    pairs = {}
    for sym in symbols:
        rates = series[sym]
        rets = core.daily_returns(rates)
        pairs[sym] = {
            "rates": rates,
            "ma20": core.moving_average(rates, 20),
            "ma50": core.moving_average(rates, 50),
            # rolling vol aligns to dates[1:], so pad the first date with None
            "rolling_vol_30d": [None] + core.rolling_volatility(rets, 30),
            "metrics": core.summarise(rates),
        }
    return {
        "base": data.BASE,
        "source": source,
        "as_of": as_of,
        "days_requested": days,
        "observations": len(dates),
        "dates": dates,
        "pairs": pairs,
        "correlation": core.correlation_matrix(series) if len(symbols) > 1 else {},
    }


def to_csv(payload: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    syms = list(payload["pairs"])
    w.writerow(["date"] + [f"GBP{s}" for s in syms])
    for i, d in enumerate(payload["dates"]):
        w.writerow([d] + [payload["pairs"][s]["rates"][i] for s in syms])
    return out.getvalue()
