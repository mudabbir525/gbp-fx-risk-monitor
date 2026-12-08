import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analytics import core


def test_daily_returns():
    assert core.daily_returns([100, 110, 99]) == pytest.approx([0.10, -0.10])


def test_volatility_of_constant_series_is_zero():
    assert core.annualised_volatility([0.01, 0.01, 0.01]) == pytest.approx(0.0)


def test_volatility_scales_with_sqrt_252():
    rets = [0.01, -0.01] * 10
    daily_sd = 0.01 * math.sqrt(20 / 19)       # sample standard deviation
    assert core.annualised_volatility(rets) == pytest.approx(daily_sd * math.sqrt(252))


def test_rolling_volatility_has_leading_nones():
    out = core.rolling_volatility([0.01, -0.02, 0.015, 0.0, 0.01], window=3)
    assert out[:2] == [None, None] and all(v is not None for v in out[2:])


def test_moving_average():
    assert core.moving_average([1, 2, 3, 4], 2) == [None, 1.5, 2.5, 3.5]


def test_max_drawdown():
    assert core.max_drawdown([100, 120, 90, 110]) == pytest.approx(-0.25)
    assert core.max_drawdown([1, 2, 3]) == 0.0


def test_historical_var_known_distribution():
    rets = [(-i) / 1000 for i in range(1, 101)]         # -0.1% ... -10%
    var95 = core.historical_var(rets, 0.95)
    assert 0.09 < var95 < 0.10
    assert core.historical_var(rets, 0.99) > var95


def test_var_requires_enough_data():
    assert core.historical_var([0.01] * 5) is None


def test_parametric_var_close_to_historical_for_normal_like_data():
    import random
    random.seed(1)
    rets = [random.gauss(0, 0.005) for _ in range(5000)]
    assert core.parametric_var(rets, 0.95) == pytest.approx(core.historical_var(rets, 0.95), rel=0.15)


def test_parametric_var_rejects_other_confidence():
    with pytest.raises(ValueError):
        core.parametric_var([0.01] * 30, 0.9)


def test_correlation_perfect_and_inverse():
    a = [1, 2, 3, 4, 5]
    assert core.correlation(a, [2, 4, 6, 8, 10]) == pytest.approx(1.0)
    assert core.correlation(a, [5, 4, 3, 2, 1]) == pytest.approx(-1.0)


def test_zscore_flags_a_big_move():
    rets = [0.001, -0.001] * 50 + [0.05]
    assert core.zscore_latest(rets) > 10


def test_correlation_matrix_is_symmetric_with_unit_diagonal():
    series = {"A": [1, 1.1, 1.05, 1.2, 1.15, 1.3], "B": [2, 2.1, 2.2, 2.1, 2.4, 2.3], "C": [3, 2.9, 3.1, 3.0, 3.3, 3.2]}
    m = core.correlation_matrix(series)
    assert all(m[k][k] == 1.0 for k in m)
    assert m["A"]["B"] == pytest.approx(m["B"]["A"])


def test_summarise_has_expected_keys():
    rates = [1.25 + 0.01 * math.sin(i / 3) for i in range(120)]
    keys = core.summarise(rates).keys()
    assert {"latest", "vol_30d", "max_drawdown", "var95_1d", "var99_1d", "zscore_latest"} <= set(keys)
