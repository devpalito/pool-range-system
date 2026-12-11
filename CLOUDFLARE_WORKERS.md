# Cloudflare Workers deployment

This Worker is a read-only scheduled monitor and JSON report endpoint. It does not sign, submit, or execute transactions. It does not automatically change liquidity ranges.

## Schedules (UTC)

- `0 */2 * * *`: monitor all configured pools every two hours.
- `30 6 * * *`: daily report at 06:30 UTC (07:30 Africa/Lagos).

Cloudflare Cron Triggers use UTC. The daily trigger is therefore 06:30 UTC.

## Deploy

1. Create a Workers KV namespace:
   `npx wrangler kv namespace create POOL_MONITOR_KV`
2. Put the returned namespace ID in `wrangler.jsonc`, replacing `REPLACE_WITH_KV_NAMESPACE_ID`.
3. Install Wrangler and authenticate:
   `npm install -D wrangler`
   `npx wrangler login`
4. Set secrets (never commit them or paste them into chat):
   `npx wrangler secret put WALLET_ADDRESS`
   Enter the public Ethereum address when prompted.
   `npx wrangler secret put THEGRAPH_API_KEY`
   Enter your The Graph Studio API key when prompted.
5. Deploy from the repository root:
   `npx wrangler deploy`

The optional Uniswap Trading API key is not needed: this Worker only reads pool data and indexed wallet positions.

## Endpoints

- `/health`: deployment health.
- `/status`: latest pool-check JSON stored in KV.
- `/report/YYYY-MM-DD`: daily JSON report stored in KV.

Keep these endpoints private if you later add account-specific information. The current responses expose public pool data and a public wallet address only, but the report is not an authenticated dashboard.

## Validation before relying on alerts

- Confirm the configured pool addresses and token symbols in the official DEX interfaces.
- Deploy to a staging Worker first and inspect `/status` after manually triggering a test schedule.
- Confirm the Worker logs show successful reads for all seven pools. Any failed lookup is explicitly `DATA_UNAVAILABLE`, not `IN_RANGE`.
- This Worker does not generate candlestick charts. The existing Python charting/report pipeline remains separate and needs a separate port or external scheduled runner.
- No schedule is active until this Worker is deployed and the Cron Triggers propagate.
