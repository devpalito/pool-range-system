"""Uniswap connector — uses UNISWAP_API_KEY when present, else public fallback.
Reads from environment / .env (never hardcode keys).
Endpoint: The Graph gateway Uniswap V3 subgraph. Override via UNISWAP_GATEWAY_URL / UNISWAP_SUBGRAPH_ID.
Wallet: set WALLET_ADDRESS=0x... in .env for personalized quotes (public address only).
Never put private keys / seed phrases in .env — this system is quote/monitor-only.
"""
import os, json, urllib.request

def load_dotenv(path=None):
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())

load_dotenv()

DEFAULT_SWAPPER = "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"

def wallet_address():
    """Public wallet address for quotes/monitoring. Never a private key."""
    w = os.getenv("WALLET_ADDRESS", "").strip()
    if w.startswith("0x") and len(w) == 42:
        return w
    return DEFAULT_SWAPPER

UNISWAP_V3_ETH_POOLS = {  # known conservative pools (verify in UI before depositing)
    "WETH/USDC 0.05%": "0x88e6a0c2ddd26feeb64f039a2c41296fcb377fba7",
    "USDC/USDT 0.01%": "0x3416cf6c891457f8838d2c46e0a63b5f233f4b5e",
    "WBTC/WETH 0.05%": "0xcbcdf9626bccd2ca2b5a068c0de1df35b1688f32",
}
UNISWAP_V3_BASE_POOLS = {
    "WETH/USDC 0.05%": "0xd0b53d9277642d899df5c898a86fada7aacbad",
}

def _gateway_url():
    gw = os.getenv("UNISWAP_GATEWAY_URL", "https://gateway.thegraph.com/api").rstrip("/")
    sub = os.getenv("UNISWAP_SUBGRAPH_ID", "")
    key = os.getenv("UNISWAP_API_KEY", "")
    if key and sub:
        return f"{gw}/{key}/subgraphs/id/{sub}"
    return None

def _post_graphql(query, variables=None):
    url = _gateway_url()
    if not url:
        return {"connected": False, "reason": "UNISWAP_API_KEY or UNISWAP_SUBGRAPH_ID missing — using public fallback"}
    payload = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json", "User-Agent": "pool-system/2.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return {"connected": True, "data": json.loads(r.read().decode())}

def fetch_top_pools(first=10):
    q = """query($first:Int!){ pools(first:$first, orderBy:totalValueLockedUSD, orderDirection:desc){ id token0{symbol} token1{symbol} feeTier totalValueLockedUSD volumeUSD txCount tick sqrtPrice } }"""
    return _post_graphql(q, {"first": first})

def fetch_wallet_positions(wallet=None, first=20):
    """Read-only: list Uniswap V3 NFT positions owned by wallet. Needs gateway key."""
    w = (wallet or wallet_address()).lower()
    q = """query($w:String!,$first:Int!){ positions(first:$first, where:{owner:$w}, orderBy:liquidity, orderDirection:desc){ id owner pool{id token0{symbol} token1{symbol} feeTier} tickLower tickUpper liquidity depositedToken0 depositedToken1 } }"""
    r = _post_graphql(q, {"w": w, "first": first})
    if not r.get("connected"):
        return r
    try:
        return {"connected": True, "wallet": w, "positions": r["data"]["data"]["positions"]}
    except Exception as e:
        return {"connected": True, "wallet": w, "error": str(e)}

def trade_quote(token_in="0x0000000000000000000000000000000000000000", token_out="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48", amount="1000000000000000000", chain_id="1", swapper=None):
    """Quote-only via Uniswap Trading API (no on-chain execution). Uses UNISWAP_API_KEY + UNISWAP_TRADE_API_URL."""
    base = os.getenv("UNISWAP_TRADE_API_URL", "https://trade-api.gateway.uniswap.org/v1").rstrip("/")
    key = os.getenv("UNISWAP_API_KEY", "")
    if not key:
        return {"connected": False, "reason": "UNISWAP_API_KEY missing"}
    sw = swapper or wallet_address()
    body = json.dumps({"type": "EXACT_INPUT", "amount": amount, "tokenInChainId": chain_id,
                         "tokenOutChainId": chain_id, "tokenIn": token_in, "tokenOut": token_out,
                         "swapper": sw,
                         "autoSlippage": "DEFAULT", "routingPreference": "BEST_PRICE"}).encode()
    req = urllib.request.Request(f"{base}/quote", data=body,
        headers={"Content-Type": "application/json", "x-api-key": key,
                 "x-universal-router-version": "2.1.2",
                 "x-agent-info": '{"integration_name":"swap-integration","decision_origin":"autonomous","version":"1.6.0"}',
                 "User-Agent": "pool-system/2.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode())
    out = {"connected": True, "routing": d.get("routing"), "requestId": d.get("requestId"), "swapper": sw}
    q = (d.get("quote") or {}) if isinstance(d.get("quote"), dict) else {}
    for k in ("amountOut", "amountIn", "gasFeeUsd", "priceImpact"):
        if q.get(k) is not None:
            out[k] = q.get(k)
    return out


def pool_day_datas(pool_id, days=30):
    q = """query($id:String!){ poolDayDatas(first:30, orderBy:date, orderDirection:desc, where:{pool:$id}){ date tvlUSD volumeUSD close open high low } }"""
    r = _post_graphql(q, {"id": pool_id.lower()})
    if r.get("connected"):
        try:
            return sorted(r["data"]["data"]["poolDayDatas"], key=lambda x: x["date"])[-days:]
        except Exception as e:
            return {"connected": True, "error": str(e)}
    return r

if __name__ == "__main__":
    print("Uniswap connected:", bool(_gateway_url()))
    print("Wallet (swapper):", wallet_address())
    print(json.dumps(fetch_top_pools(3), indent=2)[:1200])
