"""Read-only Uniswap/The Graph data plus optional quote-only Trading API helpers."""
import os,json,urllib.request
def load_dotenv(path=None):
 if path is None: path=os.path.join(os.path.dirname(os.path.abspath(__file__)),".env")
 if os.path.exists(path):
  for line in open(path):
   line=line.strip()
   if line and not line.startswith("#") and "=" in line:
    k,v=line.split("=",1); os.environ.setdefault(k.strip(),v.strip())
load_dotenv()
def wallet_address():
 w=os.getenv("WALLET_ADDRESS","").strip()
 return w if w.startswith("0x") and len(w)==42 else ""
def _gateway_url():
 gw=os.getenv("THEGRAPH_GATEWAY_URL","https://gateway.thegraph.com/api").rstrip("/")
 key=os.getenv("THEGRAPH_API_KEY","")
 sub=os.getenv("UNISWAP_V3_ETH_SUBGRAPH_ID","5zvR82QoaXYFyDEKLZ9t6v9adgnptxYpKpSbxtgVENFV")
 return f"{gw}/{key}/subgraphs/id/{sub}" if key and sub else None
def _post_graphql(query,variables=None):
 url=_gateway_url()
 if not url: return {"connected":False,"reason":"THEGRAPH_API_KEY missing"}
 payload=json.dumps({"query":query,"variables":variables or {}}).encode()
 req=urllib.request.Request(url,data=payload,headers={"Content-Type":"application/json","User-Agent":"pool-range-system/2.1"})
 with urllib.request.urlopen(req,timeout=25) as r: data=json.loads(r.read().decode())
 if data.get("errors"): return {"connected":False,"reason":str(data["errors"])[:300]}
 return {"connected":True,"data":data}
def fetch_top_pools(first=10):
 q="""query($first:Int!){ pools(first:$first, orderBy:totalValueLockedUSD, orderDirection:desc){ id token0{symbol} token1{symbol} feeTier totalValueLockedUSD volumeUSD txCount tick sqrtPrice } }"""
 return _post_graphql(q,{"first":first})
def fetch_wallet_positions(wallet=None,first=20):
 w=(wallet or wallet_address()).lower()
 if not w.startswith("0x") or len(w)!=42: return {"connected":False,"reason":"Invalid public Ethereum wallet address"}
 q="""query($w:String!,$first:Int!){ positions(first:$first, where:{owner:$w}, orderBy:liquidity, orderDirection:desc){ id owner pool{id token0{symbol} token1{symbol} feeTier} tickLower tickUpper liquidity depositedToken0 depositedToken1 } }"""
 r=_post_graphql(q,{"w":w,"first":first})
 if not r.get("connected"): return r
 try: return {"connected":True,"wallet":w,"positions":r["data"]["data"]["positions"]}
 except Exception as e: return {"connected":False,"reason":"Unexpected subgraph response: "+str(e)[:180]}
def trade_quote(token_in="0x0000000000000000000000000000000000000000",token_out="0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48",amount="1000000000000000000",chain_id="1",swapper=None):
 base=os.getenv("UNISWAP_TRADE_API_URL","https://trade-api.gateway.uniswap.org/v1").rstrip("/")
 key=os.getenv("UNISWAP_API_KEY","")
 if not key: return {"connected":False,"reason":"UNISWAP_API_KEY missing"}
 wallet=swapper or wallet_address()
 if not wallet: return {"connected":False,"reason":"Set WALLET_ADDRESS to your public Ethereum address"}
 body=json.dumps({"type":"EXACT_INPUT","amount":amount,"tokenInChainId":chain_id,"tokenOutChainId":chain_id,"tokenIn":token_in,"tokenOut":token_out,"swapper":wallet,"autoSlippage":"DEFAULT","routingPreference":"BEST_PRICE"}).encode()
 req=urllib.request.Request(base+"/quote",data=body,headers={"Content-Type":"application/json","Accept":"application/json","x-api-key":key})
 with urllib.request.urlopen(req,timeout=25) as r: d=json.loads(r.read().decode())
 q=d.get("quote") or {}
 return {"connected":True,"routing":d.get("routing"),"requestId":d.get("requestId"),"swapper":wallet,**{k:q[k] for k in ("amountOut","amountIn","gasFeeUsd","priceImpact") if k in q}}
