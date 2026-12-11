"""Read-only pool-price monitor. Never signs or submits transactions."""
import json, urllib.request
DEXSCREENER = "https://api.dexscreener.com/latest/dex/pairs"
POOLS = {
 "P1_ETH_USDC_ETH": ("ethereum","0x88e6a0c2ddd26feeb64f039a2c41296fcb377fba7","WETH","USDC"),
 "P2_USDC_USDT_ETH": ("ethereum","0x3416cf6c891457f8838d2c46e0a63b5f233f4b5e","USDC","USDT"),
 "P3_WBTC_WETH_ETH": ("ethereum","0xcbcdf9626bccd2ca2b5a068c0de1df35b1688f32","WBTC","WETH"),
 "P4_WETH_USDC_BASE": ("base","0xd0b53d9277642d899df5c87a3966a349a798f224","WETH","USDC"),
}
def _get(url):
 req=urllib.request.Request(url,headers={"User-Agent":"pool-range-system/2.1"})
 with urllib.request.urlopen(req,timeout=20) as r: return json.loads(r.read().decode())
def fetch_pool(p):
 pid=p["id"]
 if pid in POOLS: chain,address,eb,eq=POOLS[pid]
 else:
  url=p.get("pool_url","")
  if "dexscreener.com/" not in url: raise ValueError("No pool URL configured")
  chain,address="solana",url.rstrip("/").split("/")[-1]
  eb={"S1":"AAPLx","S2":"TSLAx","S3":"NVDAx"}.get(pid[:2])
  eq="USDC"
  if not eb: raise ValueError("Unknown pool")
 data=_get(f"{DEXSCREENER}/{chain}/{address}")
 pair=next((x for x in (data.get("pairs") or []) if x.get("chainId")==chain),None)
 if not pair: raise ValueError("Pool not returned by DexScreener")
 base=(pair.get("baseToken") or {}).get("symbol","").upper()
 quote=(pair.get("quoteToken") or {}).get("symbol","").upper()
 native=float(pair.get("priceNative") or 0)
 if native<=0: raise ValueError("Missing pool price")
 if (base,quote)==(eb.upper(),eq.upper()): price=native
 elif (base,quote)==(eq.upper(),eb.upper()): price=1/native
 else: raise ValueError(f"Token mismatch {base}/{quote}; expected {eb}/{eq}")
 out={"price":price,"base":eb,"quote":eq,"liquidity_usd":(pair.get("liquidity") or {}).get("usd"),"volume_h24_usd":(pair.get("volume") or {}).get("h24"),"pair_url":pair.get("url")}
 if pid.startswith(("S1","S2","S3")):
  out["price_usd"]=float(pair.get("priceUsd") or 0) if base==eb.upper() else price
  if out["price_usd"]<=0: raise ValueError("Missing on-chain token USD price")
 return out
