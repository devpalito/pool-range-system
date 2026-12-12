"""Create candlestick charts. Stock-token charts are underlying-stock proxies, not token-pool candles."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
BASE=os.path.dirname(os.path.abspath(__file__))
DATA=os.path.join(BASE,"data","snapshot.json")
POS=os.path.join(BASE,"positions.json")
OUT=os.path.join(BASE,"charts")
def draw_candles(ax,candles,title):
    xs=list(range(len(candles)))
    for i,c in enumerate(candles):
        o,h,l,cl=[float(c[k]) for k in ("open","high","low","close")]
        color="#26a69a" if cl>=o else "#ef5350"
        ax.plot([i,i],[l,h],color=color,linewidth=1)
        ax.add_patch(patches.Rectangle((i-.32,min(o,cl)),.64,max(abs(cl-o),1e-10),facecolor=color,edgecolor=color))
    step=max(1,len(xs)//8); ax.set_xticks(xs[::step])
    ax.set_xticklabels([candles[i]["time"][5:] for i in xs[::step]],rotation=30,fontsize=7)
    ax.set_title(title,fontsize=9,fontweight="bold"); ax.grid(alpha=.25)
def ratio_candles(btc,eth):
    out=[]
    for b,e in zip(btc,eth):
        if not e["open"] or not e["high"] or not e["low"] or not e["close"]: continue
        out.append({"time":e["time"],"open":b["open"]/e["open"],"high":b["high"]/e["low"],"low":b["low"]/e["high"],"close":b["close"]/e["close"]})
    return out
def main():
    os.makedirs(OUT,exist_ok=True); snap=json.load(open(DATA)); positions=json.load(open(POS)); pools=snap.get("pools",{}); made=0
    for p in positions:
        pid=p["id"]
        if pid.startswith("P2"):
            print("SKIP {}: no trustworthy historical USDC/USDT pool candles configured".format(pid)); continue
        if pid.startswith("P3"):
            candles=ratio_candles(pools["BTC-USD"]["candles"][-60:],pools["ETH-USD"]["candles"][-60:]); ylabel="ETH per WBTC"
        else:
            key={"ETH":"ETH-USD","BTC":"BTC-USD","SOL":"SOL-USD","AAPLx":"AAPL","TSLAx":"TSLA","NVDAx":"NVDA"}.get(p["chart_asset"])
            if not key or key not in pools: print("SKIP {}: no candles for {}".format(pid,p["chart_asset"])); continue
            candles=pools[key]["candles"][-60:]; ylabel="USD"
        if not candles: print("SKIP {}: empty candles".format(pid)); continue
        fig,ax=plt.subplots(figsize=(9,4.5)); title="{} — {} | {} / {}".format(pid,p["pool"],p["chain"],p["dex"])
        if pid.startswith(("S1","S2","S3")): title+=" | underlying-stock proxy; pool price checked separately"
        draw_candles(ax,candles,title); ax.axhspan(p["range_low"],p["range_high"],alpha=.10,label="configured LP range")
        ax.axhline(p["range_low"],linestyle="--",linewidth=1); ax.axhline(p["range_high"],linestyle="--",linewidth=1)
        ax.axhline(p["reference_price"],linestyle=":",linewidth=1,label="reference")
        ax.set_ylabel(ylabel); ax.legend(fontsize=7,loc="upper left"); fig.tight_layout()
        fn=os.path.join(OUT,pid+".png"); fig.savefig(fn,dpi=150); plt.close(fig); made+=1; print("OK",fn)
    print("Charts generated:",made,"(P2 omitted until a reliable pool OHLCV source is configured)")
if __name__=="__main__": main()
