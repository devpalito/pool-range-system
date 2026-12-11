# Deploy the pool-range system yourself

This repo is quote/monitor-only: it fetches pool data, builds candlestick
charts with LP-range overlays, and prints 2h REPOSITION alerts. It never
signs or submits swaps.

## 1. Configure secrets (never commit them)

```bash
cp .env.example .env   # then fill in values locally
```

| Variable | Where it comes from |
|---|---|
| `UNISWAP_API_KEY` | developers.uniswap.org (Trading API) |
| `UNISWAP_TRADE_API_URL` | default `https://trade-api.gateway.uniswap.org/v1` |
| `TRADINGVIEW_API_KEY` / `TRADINGVIEW_DATA_URL` | only if your vendor needs it |
| `ALERT_WEBHOOK_SECRET` | any random string you invent |

On hosted platforms set the same keys as **environment variables** in the
dashboard (Render / Railway / Fly / VPS), not in the repo.

## 2. Run locally

```bash
python3 fetch_data_v2.py
python3 make_charts.py
python3 check_2h.py
```

Schedule every 2h with cron: `0 */2 * * * cd /path/to/repo && python3 fetch_data_v2.py && python3 make_charts.py && python3 check_2h.py`

TradingView alerts: run `python3 alert_server.py`, point your TradingView
webhook at `http://YOUR-HOST:8765/tv-alert` (via tunnel), body:
`{"secret":"<ALERT_WEBHOOK_SECRET>","symbol":"ETHUSD","price":{{close}},"note":"near edge"}`.

## 3. Deploy options

- **Render/Railway (easiest):** new repo → Python service, run command above
  on a schedule (cron job). Add env vars in dashboard. No login system is
  included — add your platform's basic-auth or keep the service private.
- **VPS:** clone, add `.env`, add the cron line, optionally serve
  `charts/` + `reports/` with nginx.
- There are intentionally **no app logins** in this repo. Do not add your
  API keys to any login page or frontend.

## Safety

- Quotes are read-only. Any swap still happens in YOUR wallet after YOUR
  explicit approval — this system cannot move funds.
- If an API key was ever pasted in chat or committed, rotate it at the source.
