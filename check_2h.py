"""Read-only pool health check. Unavailable reads are never labelled IN_RANGE."""
import json, os, datetime
from pool_monitor import fetch_pool
BASE=os.path.dirname(os.path.abspath(__file__))
def check_positions(positions):
 rows=[]
 for p in positions:
  try:
   live=fetch_pool(p); px=live["price"]; lo=float(p["range_low"]); hi=float(p["range_high"])
   if not lo<=px<=hi: status="OUT_OF_RANGE *** REPOSITION ***"
   elif min(px-lo,hi-px)<=(hi-lo)*0.03: status="IN_RANGE (NEAR_EDGE)"
   else: status="IN_RANGE"
   if p["id"].startswith(("S1","S2","S3")):
    try:
     from make_daily_report import live_price
     sym={"S1":"AAPL","S2":"TSLA","S3":"NVDA"}[p["id"][:2]]
     spot=live_price("stock",sym)
     gap=abs(live["price_usd"]-spot)/spot if spot else None
     if gap is not None and gap>0.02: status+=" (ONCHAIN/SPOT GAP >2% — REVIEW)"
    except Exception:
     status+=" (SPOT COMPARISON UNAVAILABLE)"
   p["_live_pool"]=live; rows.append((p,px,status))
  except Exception as exc: rows.append((p,None,"DATA_UNAVAILABLE — "+str(exc)[:160]))
 return rows
if __name__=="__main__":
 positions=json.load(open(os.path.join(BASE,"positions.json")))
 print("READ-ONLY POOL CHECK —",datetime.datetime.now(datetime.timezone.utc).isoformat())
 rows=check_positions(positions)
 unavailable=0
 for p,px,status in rows:
  if px is None:
   unavailable+=1
   print(p["id"],status)
  else:
   live=p.get("_live_pool",{})
   print("{} {}: {} {}/{} range [{},{}] -> {}; liquidity {}; h24 {}".format(p["id"],p["pool"],px,live.get("quote"),live.get("base"),p["range_low"],p["range_high"],status,live.get("liquidity_usd","n/a"),live.get("volume_h24_usd","n/a")))
 if unavailable:
  print("ERROR: {} pool(s) unavailable; do not rely on this check".format(unavailable))
  raise SystemExit(2)
