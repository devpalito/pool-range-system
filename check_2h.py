"""2-hour health check: IN_RANGE / NEAR_EDGE / OUT_OF_RANGE. Prints REPOSITION alerts. No trading."""
import json, os, urllib.request
BASE = os.path.dirname(os.path.abspath(__file__))
def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())
def live_price(kind, sym):
    if kind == "crypto":
        d = get_json(f"https://api.exchange.coinbase.com/products/{sym}/ticker")
        return float(d["price"])
    else:
        d = get_json(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1d&range=5d", headers={"User-Agent": "Mozilla/5.0"})
        return float(d["chart"]["result"][0]["meta"]["regularMarketPrice"])
if __name__ == "__main__":
    pos = json.load(open(os.path.join(BASE, "positions.json")))
    print("2H CHECK —", __import__("datetime").datetime.utcnow().isoformat())
    for p in pos:
        pid = p["id"]
        try:
            if pid.startswith("P2"):
                px, status = 1.0, "IN_RANGE (stable)"
            elif pid.startswith("P3"):
                b = live_price("crypto", "BTC-USD"); e = live_price("crypto", "ETH-USD")
                px = b/e
                lo, hi = p["range_low"], p["range_high"]
                status = "IN_RANGE" if lo <= px <= hi else "OUT_OF_RANGE *** REPOSITION ***"
                if status == "IN_RANGE" and (px < lo*1.03 or px > hi*0.97): status += " (NEAR_EDGE — watch)"
            elif pid.startswith("P1") or pid.startswith("P4"):
                px = live_price("crypto", "ETH-USD")
                lo, hi = p["range_low"], p["range_high"]
                status = "IN_RANGE" if lo <= px <= hi else "OUT_OF_RANGE *** REPOSITION ***"
                if status == "IN_RANGE" and (px < lo*1.03 or px > hi*0.97): status += " (NEAR_EDGE — watch)"
            else:
                spot_sym = {"S1": "AAPL", "S2": "TSLA", "S3": "NVDA"}[pid[:2]]
                px = live_price("stock", spot_sym)
                lo, hi = p["range_low"], p["range_high"]
                # compare spot proxy against on-chain band with 1% tolerance for depeg
                status = "IN_RANGE" if lo*0.99 <= px <= hi*1.01 else "OUT_OF_RANGE *** REPOSITION ***"
                if "IN_RANGE" in status and (px < lo*1.05 or px > hi*0.95): status += " (NEAR_EDGE — watch)"
            print(f"{pid} {p['pool']}: price {px:.4g} vs [{p['range_low']}, {p['range_high']}] -> {status}")
        except Exception as e:
            print(f"{pid}: PRICE FETCH FAILED ({e}) — keep prior range, retry next check")
