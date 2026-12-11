"""make_daily_report.py — daily LP report with wallet linked (read-only).
Reads: positions.json, data/snapshot.json (if present), .env WALLET_ADDRESS
Runs: live 2h-style check + optional Uniswap wallet positions via uniswap_client.
Writes: reports/daily_YYYY-MM-DD.md
Never needs private keys. Educational only, not financial advice.
Usage:
  python3 make_daily_report.py
  python3 make_daily_report.py --date 2026-12-12
"""
import os, sys, json, datetime, urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))

def load_dotenv():
    p = os.path.join(BASE, ".env")
    if os.path.exists(p):
        with open(p) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
load_dotenv()

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())

def live_price(kind, sym):
    if kind == "crypto":
        d = get_json("https://api.exchange.coinbase.com/products/" + sym + "/ticker")
        return float(d["price"])
    else:
        d = get_json("https://query1.finance.yahoo.com/v8/finance/chart/" + sym + "?interval=1d&range=5d",
                     headers={"User-Agent": "Mozilla/5.0"})
        return float(d["chart"]["result"][0]["meta"]["regularMarketPrice"])

def check_positions(positions):
    rows = []
    for p in positions:
        pid = p["id"]
        try:
            if pid.startswith("P2"):
                px = 1.0
                lo, hi = p["range_low"], p["range_high"]
                st = "IN_RANGE" if lo <= px <= hi else "OUT_OF_RANGE *** REPOSITION ***"
            elif pid.startswith("P3"):
                b = live_price("crypto", "BTC-USD")
                e = live_price("crypto", "ETH-USD")
                px = b / e
                lo, hi = p["range_low"], p["range_high"]
                st = "IN_RANGE" if lo <= px <= hi else "OUT_OF_RANGE *** REPOSITION ***"
                if "IN_RANGE" in st and (px < lo * 1.03 or px > hi * 0.97):
                    st += " (NEAR_EDGE)"
            elif pid.startswith("P1") or pid.startswith("P4"):
                px = live_price("crypto", "ETH-USD")
                lo, hi = p["range_low"], p["range_high"]
                st = "IN_RANGE" if lo <= px <= hi else "OUT_OF_RANGE *** REPOSITION ***"
                if "IN_RANGE" in st and (px < lo * 1.03 or px > hi * 0.97):
                    st += " (NEAR_EDGE)"
            else:
                spot_sym = {"S1": "AAPL", "S2": "TSLA", "S3": "NVDA"}[pid[:2]]
                px = live_price("stock", spot_sym)
                lo, hi = p["range_low"], p["range_high"]
                st = "IN_RANGE" if lo * 0.99 <= px <= hi * 1.01 else "OUT_OF_RANGE *** REPOSITION ***"
                if "IN_RANGE" in st and (px < lo * 1.05 or px > hi * 0.95):
                    st += " (NEAR_EDGE)"
        except Exception as e:
            px = None
            st = "PRICE FETCH FAILED (" + str(e)[:120] + ")"
        rows.append((p, px, st))
    return rows

def short_wallet(w):
    if w and w.startswith("0x") and len(w) == 42:
        return w[:6] + "..." + w[-4:]
    return "(not set — add WALLET_ADDRESS=0x... to .env)"

def fmt(x):
    return ("%.2f" % x) if isinstance(x, (int, float)) else "n/a"

def main():
    date_arg = None
    for a in sys.argv[1:]:
        if a.startswith("--date="):
            date_arg = a.split("=", 1)[1]
        elif len(a) == 10 and a[4] == "-":
            date_arg = a
    today = date_arg or datetime.datetime.utcnow().strftime("%Y-%m-%d")
    positions = json.load(open(os.path.join(BASE, "positions.json")))
    snap_path = os.path.join(BASE, "data", "snapshot.json")
    if os.path.exists(snap_path):
        try:
            snap = json.load(open(snap_path))
            snap_time = snap.get("asof_utc", "unknown")
        except Exception:
            snap_time = "unreadable"
    else:
        snap_time = "no snapshot yet — run ./run_2h.sh first"

    try:
        eth = live_price("crypto", "ETH-USD")
        btc = live_price("crypto", "BTC-USD")
        try:
            sol = live_price("crypto", "SOL-USD")
        except Exception:
            sol = None
        try:
            aapl = live_price("stock", "AAPL")
            tsla = live_price("stock", "TSLA")
            nvda = live_price("stock", "NVDA")
        except Exception:
            aapl = tsla = nvda = None
    except Exception as e:
        print("Live price fetch failed: " + str(e))
        eth = btc = sol = aapl = tsla = nvda = None

    rows = check_positions(positions)
    n_in = sum(1 for _, _, s in rows if s.startswith("IN_RANGE"))
    n_repo = sum(1 for _, _, s in rows if "REPOSITION" in s)

    wallet = os.getenv("WALLET_ADDRESS", "").strip()
    wallet_short = short_wallet(wallet)
    wallet_lines = []
    try:
        from uniswap_client import fetch_wallet_positions
        wres = fetch_wallet_positions()
        if wres.get("connected"):
            poss = wres.get("positions", [])
            wallet_lines.append("On-chain V3 positions found: " + str(len(poss)) + " (owner " + short_wallet(wres.get("wallet", wallet)) + ").")
            for x in poss[:10]:
                pool = x.get("pool", {})
                t0 = pool.get("token0", {}).get("symbol", "?")
                t1 = pool.get("token1", {}).get("symbol", "?")
                wallet_lines.append("- #" + str(x.get("id")) + ": " + t0 + "/" + t1 + " fee " + str(pool.get("feeTier")) + " liq " + str(x.get("liquidity")))
            if not poss:
                wallet_lines.append("No V3 NFT positions for this wallet on indexed chain — verify deposits in the Uniswap UI.")
        else:
            wallet_lines.append("On-chain lookup skipped: " + str(wres.get("reason", "gateway key missing")) + " — set UNISWAP_API_KEY to enable.")
    except Exception as e:
        wallet_lines.append("Wallet lookup unavailable: " + str(e)[:200])

    pxline = "ETH " + fmt(eth) + " / BTC " + fmt(btc) + " / SOL " + fmt(sol) + " / AAPL " + fmt(aapl) + " / TSLA " + fmt(tsla) + " / NVDA " + fmt(nvda)
    out = []
    out.append("# Daily LP Report — " + today)
    out.append("")
    out.append("Profile: Conservative — Uniswap V3 (Ethereum + Base) + xStocks on Solana. Wallet linked (read-only): " + wallet_short)
    out.append("Price snapshot (report time UTC " + datetime.datetime.utcnow().isoformat() + "): " + pxline + ".")
    out.append("Snapshot file: " + snap_time + ".")
    out.append("2h check now: **" + str(n_in) + "/" + str(len(rows)) + " IN_RANGE, " + str(n_repo) + " REPOSITION signals.**")
    out.append("")
    out.append("## Wallet (read-only, quote-only)")
    out.append("- Public address: " + wallet_short)
    for line in wallet_lines:
        out.append("- " + line)
    out.append("- System never moves funds. Any rebalance happens manually in your wallet after a REPOSITION signal.")
    out.append("- Full address stays in local .env only — reports show truncated form.")
    out.append("")
    out.append("## Positions (from positions.json)")
    out.append("")
    out.append("| ID | Pool | Chain/DEX | Fee | Ref | Range | Live | Status |")
    out.append("|----|------|-----------|-----|-----|-------|------|--------|")
    for p, px, st in rows:
        pxs = fmt(px) if px is not None else "fail"
        out.append("| " + p["id"] + " | " + p["pool"] + " | " + p["chain"] + " / " + p["dex"] + " | " + str(p.get("fee_tier", "")) + " | " + str(p.get("reference_price", "")) + " | " + str(p["range_low"]) + "-" + str(p["range_high"]) + " | " + pxs + " | " + st + " |")
    out.append("")
    out.append("## Charts (charts/)")
    for p, _, _ in rows:
        out.append("- charts/" + p["id"] + ".png")
    out.append("")
    out.append("## Next actions")
    out.append("1. If any OUT_OF_RANGE or 2x NEAR_EDGE in a row -> reposition manually in Uniswap/Raydium UI with a fresh band.")
    out.append("2. xStocks: avoid adding into Friday close/weekend; trim to half if NEAR_EDGE.")
    out.append("3. Fees are only visible in the Uniswap/Raydium UI — candle data has no fee accrual.")
    out.append("")
    out.append("*Educational only, not financial advice. Verify pools in official UIs before depositing.*")
    md = "\n".join(out) + "\n"
    os.makedirs(os.path.join(BASE, "reports"), exist_ok=True)
    fn = os.path.join(BASE, "reports", "daily_" + today + ".md")
    if os.path.exists(fn) and "--force" not in sys.argv:
        print("Exists: " + fn + " (use --force to overwrite)")
        print(md[:2000])
        return
    open(fn, "w").write(md)
    print("Wrote " + fn)
    print(str(n_in) + "/" + str(len(rows)) + " IN_RANGE, " + str(n_repo) + " REPOSITION")
    for p, px, st in rows:
        print(p["id"] + ": " + (fmt(px) if px else "fail") + " -> " + st)

if __name__ == "__main__":
    main()
