# GBP FX Risk Monitor

A web dashboard that shows how risky it is to hold sterling against other currencies. It pulls daily European Central Bank reference rates, calculates volatility, value at risk, drawdown and correlations in a Python API, and charts the results in the browser.

**Live site:** https://gbp-fx-risk-monitor.vercel.app

[![tests](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

## What it shows

- Exchange rate with 20 and 50-day moving averages
- 30-day rolling volatility (annualised)
- Risk table: volatility, maximum drawdown, 1-day value at risk at 95% and 99% (historical and normal-model), z-score of the latest move
- "What could I lose in a day?" calculator for a sterling exposure you enter
- Correlation heatmap of daily moves between the selected currencies
- CSV download of the data behind the charts

## How the pieces connect

```
 ECB rates ──► frankfurter.dev API ──► Python serverless function (/api/analytics) ──► JSON ──► browser (Chart.js)
                                                   │ falls back to
                                                   ▼
 GitHub Actions (weekdays) ──► data/snapshot.json ──► commit ──► Vercel redeploys
```

1. **Live data**: the Python function requests the selected range from the Frankfurter API.
2. **Saved data**: if that request fails or times out, the function answers from `data/snapshot.json`. A scheduled GitHub Actions job refreshes the file each weekday and commits it, which triggers a new Vercel deployment. The page shows a badge saying which source it used.
3. **Analytics**: `analytics/core.py` is standard-library Python with no dependencies, so the serverless function stays small and starts fast.
4. **Front end**: plain HTML, CSS and JavaScript with Chart.js. No build step.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest
python scripts/dev_server.py        # http://127.0.0.1:8000
```

Refresh the saved data by hand with `python scripts/refresh_snapshot.py`.

## API

`GET /api/analytics?symbols=USD,EUR,JPY&days=365`

| Parameter | Meaning |
|---|---|
| `symbols` | comma-separated: USD, EUR, JPY, CHF, AUD, CAD, INR |
| `days` | 60 to 1100 |
| `format=csv` | return the rate series as CSV |

Invalid input returns HTTP 400 with an error message. Responses are cached at the edge for 15 minutes.

## Deploy

Import the repository in Vercel. `vercel.json` already sets the output directory and bundles the Python function with its data.

## Tests

22 tests cover each calculation against known values, parameter validation, the live-to-snapshot fallback, the CSV export and the HTTP endpoint.

## Documentation

[`docs/how-it-works.md`](docs/how-it-works.md): design decisions, the maths and a step-by-step walkthrough.

## Notes

Not investment advice. Value at risk from past data describes past behaviour and can understate future losses.
