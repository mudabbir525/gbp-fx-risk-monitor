"""Download ~3 years of daily GBP rates and save them as data/snapshot.json.

Run by the scheduled GitHub Actions workflow; also usable by hand.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analytics import data  # noqa: E402


def main() -> int:
    today = date.today()
    rates = data.fetch_timeseries(today - timedelta(days=1100), today, data.SUPPORTED)
    snapshot = {
        "generated": max(rates),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "European Central Bank reference rates via frankfurter.dev",
        "base": data.BASE,
        "rates": {d: rates[d] for d in sorted(rates)},
    }
    data.SNAPSHOT_PATH.write_text(json.dumps(snapshot, separators=(",", ":")), encoding="utf-8")
    print(f"saved {len(rates)} days up to {snapshot['generated']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
