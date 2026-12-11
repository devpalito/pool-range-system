import json, urllib.request, datetime, os

BASE = os.path.dirname(os.path.abspath(__file__))

def get_json(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode())

def coinbase_candles(product, granularity=86400, n=90):
    url = f"https://api.exchange.coinbase.com/products/{product}/candles?granularity={granularity}"
    raw = get_json(url)
    raw = sorted(raw, key=lambda x: x[0])[-n:]
    # [time, low, high, open, close, volume]
    return [{"time": datetime.datetime.utcfromtimestamp(c[0]).strftime("%Y-%m-%d"),
             "low": c[1], "high": c[2], "open": c[3], "close": c[4], "volume": c[5]} for c in raw]

def yahoo_candles(symbol, rng="3mo", interval="1d", n=90):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval={interval}&range={rng}"
    d = get_json(url, headers={"User-Agent": "Mozilla/5.0"})
    res = d["chart"]["result"][0]
    ts = res["timestamp"][-n:]
    q = res["indicators"]["quote"][0]
    out = []
    for i, t in enumerate(ts):
        if q["close"][i] is None: continue
        out.append({"time": datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m-%d"),
                    "low": q["low"][i], "high": q["high"][i],
                    "open": q["open"][i], "close": q["close"][i],
                    "volume": q["volume"][i] or 0})
    return out, res["meta"].get("regularMarketPrice")

def dex_pair(chain, pair_address):
    url = f"https://api.dexscreener.com/latest/dex/pairs/{chain}/{pair_address}"
    try:
        d = get_json(url)
        pairs = d.get("pairs") or []
        return pairs[0] if pairs else None
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    os.makedirs(os.path.join(BASE, "data"), exist_ok=True)
    snapshot = {"asof_utc": datetime.datetime.utcnow().isoformat(), "pools": {}}
    # Crypto candles
    for prod in ["ETH-USD", "BTC-USD", "SOL-USD"]:
        try:
            snapshot["pools"][prod] = {"candles": coinbase_candles(prod)}
            print(f"OK {prod}: {len(snapshot['pools'][prod]['candles'])} candles, last close {snapshot['pools'][prod]['candles'][-1]['close']}")
        except Exception as e:
            print(f"FAIL {prod}: {e}")
    # Stock candles (spot proxy for xStocks)
    for sym in ["AAPL", "TSLA", "NVDA"]:
        try:
            candles, px = yahoo_candles(sym)
            snapshot["pools"][sym] = {"candles": candles, "spot_usd": px}
            print(f"OK {sym}: {len(candles)} candles, spot {px}")
        except Exception as e:
            print(f"FAIL {sym}: {e}")
    # DexScreener pool stats for xStocks + reference uni pools
    targets = [
        ("solana", "ApniVWuZbZoruTAJdyJcLBA4AVw4dkgdv5fhxo6qrazt"),  # AAPLx/USDC Raydium CLMM
    ]
    for chain, addr in targets:
        p = dex_pair(chain, addr)
        if p:
            snapshot["pools"][f"dex_{addr[:8]}"] = {
                "priceUsd": p.get("priceUsd"), "liquidity_usd": (p.get("liquidity") or {}).get("usd"),
                "volume_h24": (p.get("volume") or {}).get("h24"),
                "priceChange_h24": (p.get("priceChange") or {}).get("h24"),
                "url": p.get("url"), "base": p.get("baseToken"), "quote": p.get("quoteToken")}
            print(f"OK dex {addr[:8]}: {p.get('priceUsd')} liq {(p.get('liquidity') or {}).get('usd')}")
    # Extra xStocks search stats
    for q in ["AAPLx", "TSLAx", "NVDAx"]:
        try:
            d = get_json(f"https://api.dexscreener.com/latest/dex/search?q={q}")
            sol = [p for p in d.get("pairs", []) if p.get("chainId") == "solana"][:2]
            snapshot["pools"][f"search_{q}"] = [
                {"dex": p["dexId"], "priceUsd": p.get("priceUsd"),
                 "liq_usd": (p.get("liquidity") or {}).get("usd"),
                 "vol_h24": (p.get("volume") or {}).get("h24"),
                 "url": p.get("url"),
                 "base": p.get("baseToken", {}).get("symbol"),
                 "quote": p.get("quoteToken", {}).get("symbol")} for p in sol]
            print(f"OK search {q}")
        except Exception as e:
            print(f"FAIL search {q}: {e}")
    with open(os.path.join(BASE, "data", "snapshot.json"), "w") as f:
        json.dump(snapshot, f, indent=2)
    print("Wrote data/snapshot.json")
