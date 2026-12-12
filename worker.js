import positions from "./positions.json";

const DEX = "https://api.dexscreener.com/latest/dex/pairs";
const GRAPH = "https://gateway.thegraph.com/api";

const ETH_POOLS = {
  P1_ETH_USDC_ETH: ["ethereum", "0x88e6a0c2ddd26feeb64f039a2c41296fcb377fba", "WETH", "USDC"],
  P2_USDC_USDT_ETH: ["ethereum", "0x3416cf6c891457f8838d2c46e0a63b5f233f4b5e", "USDC", "USDT"],
  P3_WBTC_WETH_ETH: ["ethereum", "0xcbcdf9626bccd2ca2b5a068c0de1df35b1688f32", "WBTC", "WETH"],
  P4_WETH_USDC_BASE: ["base", "0xd0b53d9277642d899df5c87a3966a349a798f224", "WETH", "USDC"],
};

async function fetchJson(url, init = {}) {
  const response = await fetch(url, { ...init, signal: AbortSignal.timeout(20000) });
  if (!response.ok) throw new Error(`HTTP ${response.status} from ${new URL(url).hostname}`);
  return response.json();
}

async function readPool(position) {
  let chain, address, expectedBase, expectedQuote;
  if (ETH_POOLS[position.id]) {
    [chain, address, expectedBase, expectedQuote] = ETH_POOLS[position.id];
  } else {
    const url = position.pool_url || "";
    if (!url.startsWith("https://dexscreener.com/solana/")) throw new Error("Missing or invalid Solana pool URL");
    chain = "solana";
    address = url.replace(/\/$/, "").split("/").pop();
    expectedBase = ({ S1: "AAPLx", S2: "TSLAx", S3: "NVDAx" })[position.id.slice(0, 2)];
    expectedQuote = "USDC";
  }
  const data = await fetchJson(`${DEX}/${chain}/${address}`);
  const pair = (data.pairs || []).find(p => p.chainId === chain);
  if (!pair) throw new Error("Pair not returned by DexScreener");
  const base = (pair.baseToken?.symbol || "").toUpperCase();
  const quote = (pair.quoteToken?.symbol || "").toUpperCase();
  const native = Number(pair.priceNative || 0);
  if (!(native > 0)) throw new Error("Missing pool price");
  let price;
  if (base === expectedBase.toUpperCase() && quote === expectedQuote.toUpperCase()) price = native;
  else if (base === expectedQuote.toUpperCase() && quote === expectedBase.toUpperCase()) price = 1 / native;
  else throw new Error(`Token mismatch ${base}/${quote}; expected ${expectedBase}/${expectedQuote}`);
  return {
    price, base: expectedBase, quote: expectedQuote,
    liquidityUsd: pair.liquidity?.usd ?? null,
    volume24hUsd: pair.volume?.h24 ?? null,
    pairUrl: pair.url ?? null,
    tokenPriceUsd: position.id.startsWith("S") ? Number(pair.priceUsd || 0) : null,
  };
}

async function checkAll() {
  const results = await Promise.all(positions.map(async p => {
    try {
      const live = await readPool(p);
      const low = Number(p.range_low), high = Number(p.range_high);
      let status = live.price < low || live.price > high ? "OUT_OF_RANGE — MANUAL REVIEW" :
        Math.min(live.price - low, high - live.price) <= (high - low) * 0.03 ? "NEAR_EDGE" : "IN_RANGE";
      if (p.id.startsWith("S")) {
        const symbol = ({ S1: "AAPL", S2: "TSLA", S3: "NVDA" })[p.id.slice(0, 2)];
        try {
          const stock = await fetchJson(`https://query1.finance.yahoo.com/v8/finance/chart/${symbol}?interval=1d&range=5d`, {
            headers: { "User-Agent": "pool-range-system/2.1" },
          });
          const spot = Number(stock.chart?.result?.[0]?.meta?.regularMarketPrice || 0);
          if (!spot) throw new Error("No stock spot quote");
          if (live.tokenPriceUsd > 0 && Math.abs(live.tokenPriceUsd - spot) / spot > 0.02) status += " — TOKEN/SPOT GAP >2%";
        } catch { status += " — SPOT_COMPARISON_UNAVAILABLE"; }
      }
      return { id: p.id, pool: p.pool, chain: p.chain, price: live.price, range: [low, high], status, liquidityUsd: live.liquidityUsd, volume24hUsd: live.volume24hUsd, pairUrl: live.pairUrl };
    } catch (error) {
      return { id: p.id, pool: p.pool, status: "DATA_UNAVAILABLE", error: String(error).slice(0, 180) };
    }
  }));
  return { asOf: new Date().toISOString(), mode: "READ_ONLY", results };
}

async function walletSummary(env) {
  const wallet = (env.WALLET_ADDRESS || "").trim();
  if (!/^0x[a-fA-F0-9]{40}$/.test(wallet)) return { configured: false, reason: "WALLET_ADDRESS missing or invalid" };
  if (!env.THEGRAPH_API_KEY) return { configured: true, address: `${wallet.slice(0, 6)}...${wallet.slice(-4)}`, indexed: false, reason: "THEGRAPH_API_KEY secret not configured" };
  const subgraph = env.UNISWAP_V3_ETH_SUBGRAPH_ID || "5zvR82QoaXYFyDEKLZ9t6v9adgnptxYpKpSbxtgVENFV";
  const url = `${GRAPH}/${env.THEGRAPH_API_KEY}/subgraphs/id/${subgraph}`;
  const query = "query($w:String!){ positions(first:50, where:{owner:$w}, orderBy:liquidity, orderDirection:desc){ id owner pool{ token0{symbol} token1{symbol} feeTier } tickLower tickUpper liquidity } }";
  try {
    const data = await fetchJson(url, {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ query, variables: { w: wallet.toLowerCase() } }),
    });
    if (data.errors) throw new Error(JSON.stringify(data.errors).slice(0, 200));
    return { configured: true, address: `${wallet.slice(0, 6)}...${wallet.slice(-4)}`, indexed: true, positions: data.data?.positions || [] };
  } catch (error) {
    return { configured: true, address: `${wallet.slice(0, 6)}...${wallet.slice(-4)}`, indexed: false, reason: String(error).slice(0, 200) };
  }
}

export default {
  async scheduled(controller, env, ctx) {
    const isDaily = controller.cron === "30 6 * * *";
    const check = await checkAll();
    await env.POOL_MONITOR_KV.put("latest:monitor", JSON.stringify(check));
    if (isDaily) {
      const wallet = await walletSummary(env);
      const report = { generatedAt: new Date().toISOString(), monitor: check, wallet, transactionExecution: false };
      const day = new Date().toISOString().slice(0, 10);
      await env.POOL_MONITOR_KV.put(`report:${day}`, JSON.stringify(report));
      console.log("Daily read-only pool report stored", day, check.results.map(x => [x.id, x.status]));
    } else {
      console.log("Read-only pool check", check.results.map(x => [x.id, x.status]));
    }
    if (check.results.some(x => x.status === "DATA_UNAVAILABLE")) throw new Error("One or more pool reads unavailable; inspect stored monitor result");
  },
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/health") return Response.json({ ok: true, mode: "READ_ONLY" });
    if (url.pathname === "/status" || url.pathname.startsWith("/report/")) {
      const token = env.STATUS_TOKEN || "";
      if (!token || request.headers.get("authorization") !== `Bearer ${token}`) {
        return Response.json({ error: "Unauthorized" }, { status: 401 });
      }
    }
    if (url.pathname === "/status") {
      const value = await env.POOL_MONITOR_KV.get("latest:monitor");
      return value ? new Response(value, { headers: { "content-type": "application/json" } }) : Response.json({ error: "No scheduled check stored yet" }, { status: 404 });
    }
    if (url.pathname.startsWith("/report/")) {
      const day = url.pathname.slice("/report/".length);
      if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return Response.json({ error: "Use /report/YYYY-MM-DD" }, { status: 400 });
      const value = await env.POOL_MONITOR_KV.get(`report:${day}`);
      return value ? new Response(value, { headers: { "content-type": "application/json" } }) : Response.json({ error: "Report not found" }, { status: 404 });
    }
    if (env.ASSETS && request.method === "GET") return env.ASSETS.fetch(request);
    return Response.json({ service: "pool-range-system", endpoints: ["/health", "/status", "/report/YYYY-MM-DD", "/"], dashboard: "/", mode: "READ_ONLY" });
  },
};
