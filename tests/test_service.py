import json
import sys
import threading
from datetime import date
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analytics import data, service


def fake_live(start, end, symbols, base="GBP"):
    rates = {}
    d = date(2026, 1, 1)
    for i in range(200):
        day = date.fromordinal(d.toordinal() + i).isoformat()
        rates[day] = {s: 1.0 + 0.001 * i + (0.0005 if i % 2 else 0) for s in symbols}
    return rates


def failing(*_a, **_k):
    raise data.DataUnavailable("network down")


def test_live_source_used_when_available():
    p = service.build_response(120, ["USD", "EUR"], today=date(2026, 7, 1), fetcher=fake_live)
    assert p["source"] == "live" and p["observations"] == 200
    assert set(p["pairs"]) == {"USD", "EUR"}
    assert len(p["pairs"]["USD"]["rolling_vol_30d"]) == len(p["dates"])


def test_falls_back_to_snapshot_when_live_fails():
    p = service.build_response(365, ["USD", "JPY"], fetcher=failing)
    assert p["source"] == "snapshot"
    assert p["observations"] > 100
    assert p["pairs"]["JPY"]["metrics"]["latest"] > 50      # sensible yen level


def test_snapshot_file_is_well_formed():
    snap = data.load_snapshot()
    assert snap["base"] == "GBP" and len(snap["rates"]) > 500
    one = next(iter(snap["rates"].values()))
    assert set(data.SUPPORTED) <= set(one)


def test_parameter_validation():
    assert service.parse_params({"days": ["90"], "symbols": ["usd, eur,usd"]}) == (90, ["USD", "EUR"])
    for q in ({"days": ["abc"]}, {"days": ["5"]}, {"days": ["99999"]}, {"symbols": ["XYZ"]}, {"symbols": [","]}):
        with pytest.raises(service.BadRequest):
            service.parse_params(q)


def test_single_currency_has_no_correlation_matrix():
    p = service.build_response(120, ["USD"], today=date(2026, 7, 1), fetcher=fake_live)
    assert p["correlation"] == {}


def test_csv_export():
    p = service.build_response(120, ["USD", "EUR"], today=date(2026, 7, 1), fetcher=fake_live)
    lines = service.to_csv(p).strip().splitlines()
    assert lines[0] == "date,GBPUSD,GBPEUR" and len(lines) == 201


@pytest.fixture()
def server(monkeypatch):
    monkeypatch.setattr(data, "fetch_timeseries", failing)
    monkeypatch.setattr(service.data, "fetch_timeseries", failing)
    # build_response's default fetcher was bound at import, so patch it explicitly
    monkeypatch.setattr(service.build_response, "__defaults__", (None, failing))
    sys.path.insert(0, str(ROOT / "api"))
    from api.analytics import handler
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_http_endpoint_json_and_errors(server):
    body = json.load(urlopen(f"{server}/api/analytics?symbols=USD,EUR&days=180"))
    assert body["source"] == "snapshot" and "USD" in body["pairs"]
    with pytest.raises(HTTPError) as err:
        urlopen(f"{server}/api/analytics?symbols=XYZ")
    assert err.value.code == 400


def test_http_endpoint_csv(server):
    resp = urlopen(f"{server}/api/analytics?format=csv&symbols=USD&days=90")
    assert resp.headers["Content-Type"].startswith("text/csv")
    assert resp.read().decode().startswith("date,GBPUSD")


def test_inr_is_supported_and_plausible():
    def failing(*a, **k):
        raise data.DataUnavailable("offline")
    p = service.build_response(365, ["INR"], fetcher=failing)
    assert p["pairs"]["INR"]["metrics"]["latest"] > 50
