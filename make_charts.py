"""Build candlestick PNGs with position-range overlays."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data", "snapshot.json")
POS = os.path.join(BASE, "positions.json")
OUT = os.path.join(BASE, "charts")

def draw_candles(ax, candles, title):
    opens = [c["open"] for c in candles]
    closes = [c["close"] for c in candles]
    highs = [c["high"] for c in candles]
    lows = [c["low"] for c in candles]
    xs = list(range(len(candles)))
    for i in xs:
        color = "#26a69a" if closes[i] >= opens[i] else "#ef5350"
        ax.plot([i, i], [lows[i], highs[i]], color=color, linewidth=1)
        lower = min(opens[i], closes[i]); h = abs(closes[i]-opens[i]) or (highs[i]-lows[i])*0.01
        ax.add_patch(patches.Rectangle((i-0.35, lower), 0.7, h, facecolor=color, edgecolor=color))
    step = max(1, len(xs)//8)
    ax.set_xticks(xs[::step])
    ax.set_xticklabels([candles[i]["time"][5:] for i in xs[::step]], rotation=30, fontsize=7)
    ax.set_title(title, fontsize=10, fontweight="bold")
    ax.grid(alpha=0.25)

def main():
    os.makedirs(OUT, exist_ok=True)
    snap = json.load(open(DATA))
    positions = json.load(open(POS))
    # map position -> candle key
    key_map = {"ETH": "ETH-USD", "BTC": "BTC-USD", "SOL": "SOL-USD",
               "AAPLx": "AAPL", "TSLAx": "TSLA", "NVDAx": "NVDA"}
    made = []
    eth = snap["pools"]["ETH-USD"]["candles"][-60:]
    btc = snap["pools"]["BTC-USD"]["candles"][-60:]
    for p in positions:
        # Special: stable-stable flat chart
        if p["id"] == "P2_USDC_USDT_ETH":
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.axhspan(p["range_low"], p["range_high"], color="#2962FF", alpha=0.10)
            ax.axhline(1.0, color="black", linestyle=":", linewidth=1, label="peg 1.00")
            ax.axhline(p["range_low"], color="#2962FF", linestyle="--", linewidth=1)
            ax.axhline(p["range_high"], color="#2962FF", linestyle="--", linewidth=1)
            ax.set_ylim(0.985, 1.015)
            ax.set_title(f"{p['id']} — {p['pool']} | stable range 0.99-1.01", fontsize=10, fontweight="bold")
            ax.set_ylabel("USD"); ax.grid(alpha=0.25); ax.legend(fontsize=8)
            fig.tight_layout()
            fn = os.path.join(OUT, f"{p['id']}.png")
            fig.savefig(fn, dpi=150); plt.close(fig); made.append(fn)
            print(f"OK {fn}"); continue
        # Special: WBTC/WETH ratio chart
        if p["id"] == "P3_WBTC_WETH_ETH":
            ratio = [b["close"]/e["close"] for b, e in zip(btc, eth)]
            times = [c["time"][5:] for c in eth]
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.plot(range(len(ratio)), ratio, linewidth=1.5)
            ax.axhspan(p["range_low"], p["range_high"], color="#2962FF", alpha=0.10, label="LP ratio range")
            ax.axhline(p["range_low"], color="#2962FF", linestyle="--", linewidth=1)
            ax.axhline(p["range_high"], color="#2962FF", linestyle="--", linewidth=1)
            ax.axhline(p["reference_price"], color="black", linestyle=":", linewidth=1)
            step = max(1, len(times)//8)
            ax.set_xticks(list(range(len(times)))[::step])
            ax.set_xticklabels(times[::step], rotation=30, fontsize=7)
            ax.set_title(f"{p['id']} — {p['pool']} | BTC/ETH ratio", fontsize=10, fontweight="bold")
            ax.set_ylabel("BTC per WETH equiv"); ax.grid(alpha=0.25); ax.legend(fontsize=7)
            fig.tight_layout()
            fn = os.path.join(OUT, f"{p['id']}.png")
            fig.savefig(fn, dpi=150); plt.close(fig); made.append(fn)
            print(f"OK {fn}"); continue
    for p in positions:
        asset = p["chart_asset"]
        ckey = key_map.get(asset)
        if not ckey or ckey not in snap.get("pools", {}):
            print(f"SKIP {p['id']}: no candles for {asset}")
            continue
        candles = snap["pools"][ckey]["candles"][-60:]
        fig, ax = plt.subplots(figsize=(9, 4.5))
        draw_candles(ax, candles, f"{p['id']} — {p['pool']} | {p['chain']}/{p['dex']}")
        lo, hi = p["range_low"], p["range_high"]
        ax.axhspan(lo, hi, color="#2962FF", alpha=0.10, label="LP range")
        ax.axhline(lo, color="#2962FF", linestyle="--", linewidth=1)
        ax.axhline(hi, color="#2962FF", linestyle="--", linewidth=1)
        ax.axhline(p["reference_price"], color="black", linestyle=":", linewidth=1, label=f"ref {p['reference_price']}")
        ax.legend(fontsize=7, loc="upper left")
        ax.set_ylabel("USD")
        fig.tight_layout()
        fn = os.path.join(OUT, f"{p['id']}.png")
        fig.savefig(fn, dpi=150)
        plt.close(fig)
        made.append(fn)
        print(f"OK {fn}")
    print(f"Charts: {len(made)}")

if __name__ == "__main__":
    main()
