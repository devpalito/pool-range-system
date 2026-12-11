# Pool Range System — README & Runbook

Profile: **Conservative (stables + ETH/BTC)** on **Uniswap V3 Ethereum + Base**, plus **xStocks AAPLx / TSLAx / NVDAx on Solana (Raydium CLMM)**.
Date built: 2026-12-11. Data: Coinbase candles + Yahoo spot + DexScreener pool stats.

## Connect your keys (Uniswap + TradingView-side)
1. `cp .env.example .env` (in this folder). Never commit `.env`, never post it.
2. Uniswap: paste `UNISWAP_API_KEY=` (Trading API key from developers.uniswap.org). Quote endpoint `UNISWAP_TRADE_API_URL=https://trade-api.gateway.uniswap.org/v1` is pre-configured. Verified working 2026-12-11 (HTTP 200, CLASSIC routing, quote-only — this system never executes swaps).
   Test: `python3 -c "import uniswap_client as u; print(u.trade_quote())"` → expect `{'connected': True, ...}`.
   Subgraph fallback (`UNISWAP_GATEWAY_URL`/`UNISWAP_SUBGRAPH_ID`) remains optional.
3. TradingView-side — two different things, pick yours:
   - **A) Alerts (recommended for your 2h checks):** set `ALERT_WEBHOOK_SECRET=`, run `python3 alert_server.py`, create TradingView alerts with webhook URL `http://YOUR-PC:8765/tv-alert` (use ngrok/Cloudflare tunnel for remote) and JSON body `{"secret":"SAME-SECRET","symbol":"ETHUSD","price":{{close}},"note":"near edge"}`. Hits append to `alerts.log`.
   - **B) Candle vendor (only if your "tradeview key" is from TwelveData or similar):** set `TRADINGVIEW_API_KEY=` + `TRADINGVIEW_DATA_URL=` (e.g. `https://api.twelvedata.com`). Test: `python3 tradingview_client.py`.
   Note: TradingView.com itself sells no public candle REST key — if someone sold you one, it's (B). If unsure, use (A) + the built-in public candles.
4. Run connected pipeline: `python3 fetch_data_v2.py` (tries keys first, falls back to public). Then `python3 make_charts.py && python3 check_2h.py` as before.

## What this system does
- `fetch_data.py` — pulls last 90 daily candles (ETH, BTC, SOL via Coinbase; AAPL/TSLA/NVDA via Yahoo) + live xStock pool stats via DexScreener. Saves `data/snapshot.json`.
- `positions.json / positions.csv` — the 7 positions + ranges I created for you (4 crypto + 3 stock tokens). This is the file you asked me to "send".
- `make_charts.py` — builds candlestick PNGs in `charts/` with the blue LP-range band overlaid. Re-run to refresh.
- `check_2h.py` — 2-hour health check: flags IN_RANGE / NEAR_EDGE (within 3%) / OUT_OF_RANGE + peg check for xStocks vs spot. Prints REPOSITION alerts. It does NOT trade.
- Daily report: `reports/daily_2026-12-11.md` — today's report with table + chart list. Generate a new one daily by re-running fetch + charts + copying the template.

## How to run (every 2 hours + daily)
```bash
cd pool_system
python3 fetch_data.py
python3 make_charts.py
python3 check_2h.py
```
- 2-hour check: run the 3 commands above (or via cron `0 */2 * * *`). If `check_2h.py` prints REPOSITION, manually adjust the range in Uniswap/Raydium — this system never moves funds itself.
- Daily report: run in the morning, then copy `reports/daily_2026-12-11.md` to a new date and update the status table from `check_2h.py` output.

## Important truths (please read)
1. **I cannot monitor you automatically every 2 hours or push daily alerts from here.** I have no persistent background runner or access to your wallet. The "always re-position / daily alerts" part must run on your machine (cron) or a server you control. I built you the scripts + ranges so you can do that in ~2 minutes per check.
2. **No range avoids "permanent loss" (impermanent loss).** Concentrated liquidity only *manages* it: wide ranges = fewer exits + lower fees; narrow = more fees + more IL + more repositioning. Stables have the least IL; TSLAx/NVDAx have the most. Never LP money you can't afford to see go 100% to one side if price trends out of range.
3. **xStocks extra risks:** they track US stocks but trade 24/7 on Solana while Nasdaq is closed → weekend/overnight gaps, plus depeg vs spot, plus low liquidity vs real stocks ($256K–$2.3M here). Keep sizes small, avoid holding full size over weekends, and check the DexScreener pool URL before adding.
4. Educational tooling only — not financial advice. Verify fee tiers,_tick spacing, and pool addresses in the official Uniswap / Raydium UI before depositing.

## Files you receive today
- `positions.json` + `positions.csv` (all 7 positions/ranges)
- `charts/*.png` (7 candlestick charts with ranges)
- `reports/daily_2026-12-11.md` (daily report #1)
- `data/snapshot.json` (raw prices to audit)


## Monitoring accuracy and server scheduling

The current monitor fetches each configured pool's live pair data from DexScreener and validates the returned token pair before classifying its range. A failed lookup is reported as `DATA_UNAVAILABLE`, never as `IN_RANGE`. The xStocks checks compare the on-chain token price with the underlying stock quote; a missing stock quote is separately identified. The stock candlestick charts are explicitly underlying-stock proxies, not xStock pool candles. The USDC/USDT chart is omitted until a trustworthy historical pool-candle source is configured.

The Uniswap V3 wallet-position query uses **The Graph Gateway** credentials (`THEGRAPH_API_KEY`) and the Ethereum V3 subgraph ID. The optional Uniswap Trading API key (`UNISWAP_API_KEY`) is a separate credential used only by the quote-only helper. Neither credential is a wallet connection or signing permission. Put the public wallet address in the server's local `.env`; never add private keys or seed phrases.

Copy `cron.example` to your crontab only after replacing `/absolute/path/to/pool-range-system` and checking your server's cron timezone support. The example uses Africa/Lagos at 07:30 for the daily report. Cron is not installed by GitHub commits; it must be installed on the machine running this repository.
