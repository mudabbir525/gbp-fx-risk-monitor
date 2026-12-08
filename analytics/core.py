"""Currency-risk calculations in plain Python (standard library only).

Every function takes plain lists of floats so it can be tested without any
framework and runs inside a small serverless function.
"""
from __future__ import annotations

import math
import statistics
from typing import Optional, Sequence

TRADING_DAYS = 252


def daily_returns(rates: Sequence[float]) -> list[float]:
    """Simple daily returns: r_t = p_t / p_(t-1) - 1."""
    return [rates[i] / rates[i - 1] - 1 for i in range(1, len(rates))]


def log_returns(rates: Sequence[float]) -> list[float]:
    return [math.log(rates[i] / rates[i - 1]) for i in range(1, len(rates))]


def annualised_volatility(returns: Sequence[float]) -> Optional[float]:
    """Sample standard deviation of returns scaled to a year (252 trading days)."""
    if len(returns) < 2:
        return None
    return statistics.stdev(returns) * math.sqrt(TRADING_DAYS)


def rolling_volatility(returns: Sequence[float], window: int = 30) -> list[Optional[float]]:
    """Annualised volatility over a trailing window. Leading values are None."""
    out: list[Optional[float]] = []
    for i in range(len(returns)):
        if i + 1 < window:
            out.append(None)
        else:
            out.append(annualised_volatility(returns[i + 1 - window:i + 1]))
    return out


def moving_average(values: Sequence[float], window: int) -> list[Optional[float]]:
    out: list[Optional[float]] = []
    running = 0.0
    for i, v in enumerate(values):
        running += v
        if i >= window:
            running -= values[i - window]
        out.append(running / window if i + 1 >= window else None)
    return out


def max_drawdown(rates: Sequence[float]) -> float:
    """Largest peak-to-trough fall, as a negative fraction (e.g. -0.12 = -12%)."""
    peak = rates[0]
    worst = 0.0
    for p in rates:
        peak = max(peak, p)
        worst = min(worst, p / peak - 1)
    return worst


def historical_var(returns: Sequence[float], confidence: float = 0.95) -> Optional[float]:
    """One-day historical value at risk as a positive loss fraction.

    The loss that was exceeded on only (1 - confidence) of past days.
    """
    if len(returns) < 20:
        return None
    ordered = sorted(returns)
    # linear interpolation between neighbouring observations
    pos = (1 - confidence) * (len(ordered) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    q = ordered[lo] + (ordered[hi] - ordered[lo]) * (pos - lo)
    return max(0.0, -q)


def parametric_var(returns: Sequence[float], confidence: float = 0.95) -> Optional[float]:
    """Normal-distribution VaR: mean - z * sigma (z = 1.645 at 95%, 2.326 at 99%)."""
    if len(returns) < 20:
        return None
    z = {0.95: 1.6449, 0.99: 2.3263}.get(confidence)
    if z is None:
        raise ValueError("confidence must be 0.95 or 0.99")
    return max(0.0, -(statistics.mean(returns) - z * statistics.stdev(returns)))


def zscore_latest(returns: Sequence[float], lookback: int = 90) -> Optional[float]:
    """How unusual is the latest daily move compared with the previous `lookback` days?"""
    if len(returns) < lookback + 1:
        return None
    hist = returns[-lookback - 1:-1]
    sd = statistics.stdev(hist)
    if sd == 0:
        return None
    return (returns[-1] - statistics.mean(hist)) / sd


def correlation(a: Sequence[float], b: Sequence[float]) -> Optional[float]:
    n = min(len(a), len(b))
    if n < 3:
        return None
    a, b = a[-n:], b[-n:]
    ma, mb = statistics.mean(a), statistics.mean(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))
    return num / den if den else None


def pct_change(rates: Sequence[float], periods: int) -> Optional[float]:
    if len(rates) <= periods:
        return None
    return rates[-1] / rates[-1 - periods] - 1


def summarise(rates: Sequence[float]) -> dict:
    """All headline metrics for one currency pair."""
    rets = daily_returns(rates)
    return {
        "latest": rates[-1],
        "change_1d": pct_change(rates, 1),
        "change_30d": pct_change(rates, 30),
        "change_period": rates[-1] / rates[0] - 1,
        "vol_30d": annualised_volatility(rets[-30:]),
        "vol_period": annualised_volatility(rets),
        "max_drawdown": max_drawdown(rates),
        "var95_1d": historical_var(rets, 0.95),
        "var99_1d": historical_var(rets, 0.99),
        "var95_parametric": parametric_var(rets, 0.95),
        "zscore_latest": zscore_latest(rets),
    }


def correlation_matrix(series: dict[str, Sequence[float]]) -> dict[str, dict[str, Optional[float]]]:
    """Correlation of daily returns between every pair of currencies."""
    rets = {k: daily_returns(v) for k, v in series.items()}
    return {a: {b: (1.0 if a == b else correlation(rets[a], rets[b])) for b in rets} for a in rets}
