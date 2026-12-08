"""Data access: live ECB reference rates from Frankfurter, with a saved snapshot as fallback."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

BASE_URL = "https://api.frankfurter.dev/v1"
SNAPSHOT_PATH = Path(__file__).resolve().parents[1] / "data" / "snapshot.json"
SUPPORTED = ["USD", "EUR", "JPY", "CHF", "AUD", "CAD", "INR"]
BASE = "GBP"
TIMEOUT = 6


class DataUnavailable(Exception):
    pass


def fetch_timeseries(start: date, end: date, symbols: list[str], base: str = BASE) -> dict[str, dict[str, float]]:
    """Return {date_iso: {symbol: rate}} from the live API."""
    url = f"{BASE_URL}/{start.isoformat()}..{end.isoformat()}?base={base}&symbols={','.join(symbols)}"
    req = urllib.request.Request(url, headers={"User-Agent": "gbp-fx-risk-monitor/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            payload = json.load(resp)
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
        raise DataUnavailable(str(exc)) from exc
    rates = payload.get("rates")
    if not rates:
        raise DataUnavailable("empty response from rates API")
    return rates


def load_snapshot(path: Path = SNAPSHOT_PATH) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def to_series(rates_by_date: dict[str, dict[str, float]], symbols: list[str]) -> tuple[list[str], dict[str, list[float]]]:
    """Convert {date: {sym: rate}} into aligned lists, dropping dates missing any requested symbol."""
    dates = sorted(d for d, r in rates_by_date.items() if all(s in r for s in symbols))
    return dates, {s: [rates_by_date[d][s] for d in dates] for s in symbols}


def get_rates(days: int, symbols: list[str], today: Optional[date] = None, fetcher=fetch_timeseries):
    """Try live data first; fall back to the saved snapshot. Returns (source, as_of, dates, series)."""
    today = today or date.today()
    start = today - timedelta(days=days)
    try:
        rates = fetcher(start, today, symbols)
        dates, series = to_series(rates, symbols)
        if len(dates) < 30:
            raise DataUnavailable("not enough observations")
        return "live", dates[-1], dates, series
    except DataUnavailable:
        snap = load_snapshot()
        cutoff = start.isoformat()
        subset = {d: r for d, r in snap["rates"].items() if d >= cutoff}
        dates, series = to_series(subset, symbols)
        return "snapshot", snap["generated"], dates, series
