"""TradingView-side connector.
Reality: TradingView.com has NO public REST candle API key. This module supports the two real patterns:
A) TradingView ALERT WEBHOOKS -> your machine (recommended for 2h alerts). Set ALERT_WEBHOOK_SECRET, paste the
   webhook URL + secret into your TradingView alert, run `python3 alert_server.py`, alerts append to alerts.log.
B) Vendor candle API (if your 'tradeview key' is actually TwelveData / similar). Set TRADINGVIEW_API_KEY +
   TRADINGVIEW_DATA_URL (e.g. https://api.twelvedata.com). fetch_vendor_candles() uses Bearer/api-key param.
Without keys, everything falls back to the existing public sources (Coinbase + Yahoo + DexScreener).
"""
import os, json, urllib.request, urllib.parse, datetime

def load_dotenv(path=None):
    if path is None:
        import os as _o
        path = _o.path.join(_o.path.dirname(_o.path.abspath(__file__)), ".env")
    if not _o.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            _o.environ.setdefault(k.strip(), v.strip())
load_dotenv()

def vendor_configured():
    return bool(os.getenv("TRADINGVIEW_API_KEY") and os.getenv("TRADINGVIEW_DATA_URL"))

def fetch_vendor_candles(symbol, interval="1day", limit=90):
    """Generic vendor fetch. Works with TwelveData-style: GET {DATA_URL}/time_series?symbol=X&interval=1day&apikey=K."""
    base = os.getenv("TRADINGVIEW_DATA_URL", "").rstrip("/")
    key = os.getenv("TRADINGVIEW_API_KEY", "")
    if not (base and key):
        return {"connected": False, "reason": "TRADINGVIEW_API_KEY / TRADINGVIEW_DATA_URL missing — using public fallback"}
    url = f"{base}/time_series?{urllib.parse.urlencode({'symbol': symbol, 'interval': interval, 'outputsize': limit, 'apikey': key})}"
    req = urllib.request.Request(url, headers={"User-Agent": "pool-system/2.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return {"connected": True, "data": json.loads(r.read().decode())}

def parse_tradingview_webhook(payload: dict, secret: str):
    """Validate + normalize an incoming TradingView alert POST. Expected JSON: {secret, symbol, price, note}."""
    if payload.get("secret") != secret:
        return {"ok": False, "error": "bad secret"}
    return {"ok": True, "symbol": payload.get("symbol"), "price": payload.get("price"),
            "note": payload.get("note", ""), "at": datetime.datetime.utcnow().isoformat()}

if __name__ == "__main__":
    print("Vendor configured:", vendor_configured())
