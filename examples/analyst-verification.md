# CoinGecko Analyst key — live verification

Captured 14 Dec 2026, 09:17 WIB, against `https://pro-api.coingecko.com`
with the complimentary hackathon Analyst API key (key not recorded here).
All three calls returned HTTP 200.

## Calls made

1. `GET /api/v3/ping` → HTTP 200, `{"gecko_says": "(V3) To the Moon!"}`.
2. `GET /api/v3/coins/markets?vs_currency=usd&category=solana-ecosystem&order=market_cap_desc&per_page=15&page=1&price_change_percentage=1h,24h,7d`
   → HTTP 200, 15 rows. Head of the universe at capture:
   SOL $57.23 (market cap $34.0B, 24h volume $1,611.7M, 24h −0.48%),
   behind the stablecoins USDT/USDC. `last_updated` 2026-12-14T02:16:58Z.
3. `GET /api/v3/onchain/networks/solana/tokens/JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN/pools`
   → HTTP 200. This is the Analyst/Pro-gated onchain endpoint LongTail
   Scout's client calls when a key is present. Top pool returned:
   JUP / SOL on Meteora (`C8Gr6AUuq9hEdSYJzoEpNcdjpojPZwqG5MtQbeouNNwg`),
   JUP $0.20159, reserve $1,364,675.61, 24h volume $648,892.46,
   24h price change −0.04%, 536 buys / 408 sells in 24h.

## What this proves

The Analyst key works on the pro host, including the onchain pools
endpoint that the public/keyless API does not serve. Setting
`COINGECKO_API_KEY` in the environment switches LongTail Scout to this
same pro host and header; the keyless path remains the default fallback.

Data: Powered by CoinGecko API.
