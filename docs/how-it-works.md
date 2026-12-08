# How it works

## 1. What this is and why it exists

Anyone who earns, pays or invests in a foreign currency carries exchange-rate risk. Treasury teams and risk analysts measure it with a small set of standard numbers. This project computes those numbers from real data and presents them on a page that updates itself, so the work can be viewed by sharing a link rather than running code. It deliberately connects several different pieces: an external data API, a Python back end, scheduled automation, a browser front end and cloud hosting.

## 2. Request lifecycle

1. The browser loads `public/index.html` and `app.js` (static files).
2. `app.js` calls `/api/analytics?symbols=…&days=…`.
3. `api/analytics.py` (a Vercel serverless function) validates the parameters (`analytics/service.py`). Bad input returns 400.
4. `analytics/data.py` requests the date range from Frankfurter with a 6-second timeout.
5. If that fails, it reads `data/snapshot.json` and filters to the requested range. The response says which source was used.
6. `analytics/core.py` calculates the measures; `service.build_response` assembles the JSON.
7. The browser draws cards, two charts, tables and the correlation grid. The source badge turns green for live data and amber for the saved snapshot.

## 3. The measures

| Measure | Calculation | Why it matters |
|---|---|---|
| Daily return | `p_t / p_(t-1) − 1` | Basis for every risk number |
| Annualised volatility | sample standard deviation of daily returns × √252 | Typical size of moves, in % per year |
| Rolling volatility | the same over a trailing 30-day window | Shows calm and stressed periods |
| Maximum drawdown | largest fall from a previous peak | Worst peak-to-trough experience |
| Historical VaR (95%, 99%) | 5th (or 1st) percentile of past daily returns, interpolated | Loss exceeded on only 5% (or 1%) of days |
| Normal-model VaR | `mean − z·σ` with z = 1.645 / 2.326 | Comparison; assumes bell-shaped returns |
| Z-score of latest move | (latest return − mean) / standard deviation of the previous 90 days | Flags an unusually large day |
| Correlation | Pearson correlation of daily returns | Whether currencies move together |

Historical and normal-model VaR are shown side by side because a gap between them signals returns that are not normally distributed.

## 4. Design decisions

| Decision | Reason |
|---|---|
| Standard-library Python only | Small, fast-starting serverless bundle and nothing to install in production. Every formula is visible. |
| Saved snapshot fallback | The page keeps working if the data provider is slow or down, and the badge is honest about it. |
| Scheduled refresh through GitHub Actions | Keeps saved data current with no server to maintain. |
| Edge caching (15 minutes) | Protects the free data provider and makes repeat visits fast. |
| Same handler used locally and on Vercel | `scripts/dev_server.py` reuses the production code, so local behaviour matches. |
| No front-end build step | Fewer moving parts; the site is plain files. |
| Input validation with clear 400 errors | An API should fail predictably. |

## 5. Run it, step by step

1. Install Python 3.11 or newer.
2. `python -m venv .venv && source .venv/bin/activate`
3. `pip install -r requirements.txt`
4. `pytest` to confirm everything passes.
5. `python scripts/dev_server.py` and open http://127.0.0.1:8000.
6. Try other currencies and periods; download the CSV.
7. Optional: `python scripts/refresh_snapshot.py` to refresh the saved data.

## 6. Deploying

1. Push the repository to GitHub.
2. In Vercel choose "Add New Project" and import it. No framework or build command is needed.
3. Each push to `main` redeploys automatically, including the daily snapshot commits.

## 7. Limitations and next steps

- Reference rates are published once a day, so this is a daily-risk view, not a trading screen.
- Historical VaR assumes the future resembles the sampled period.
- Next steps: add more currencies, a stress-test scenario (for example a 10% sterling fall) and an interest-rate series from the Bank of England.
