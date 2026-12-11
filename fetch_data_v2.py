"""fetch_data_v2 — tries authenticated APIs first, falls back to public sources. Never prints keys."""
import os, json, datetime
import fetch_data as pub
from uniswap_client import fetch_top_pools
from tradingview_client import vendor_configured, fetch_vendor_candles

BASE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    print("== v2 fetch: authenticated-first, public fallback ==")
    print("Uniswap key present:", bool(os.getenv("UNISWAP_API_KEY")), "| Vendor key present:", vendor_configured())
    try:
        uni = fetch_top_pools(5)
        print("Uniswap:", "connected" if uni.get("connected") else f"fallback ({uni.get('reason')})")
    except Exception as e:
        print("Uniswap error (fallback to public):", str(e)[:200])
    if vendor_configured():
        try:
            print("Vendor sample:", json.dumps(fetch_vendor_candles("AAPL", "1day", 2))[:300])
        except Exception as e:
            print("Vendor error (fallback to public):", str(e)[:200])
    else:
        print("Vendor: not configured — using Yahoo/Coinbase public candles")
    pub.__name__  # reuse module
    # run the public pipeline (always works, keys or not)
    import runpy
    runpy.run_path(os.path.join(BASE, "fetch_data.py"), run_name="__main__")
