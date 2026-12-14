# LongTail Scout — Solana token due-diligence & momentum agent

An autonomous research agent for the Solana long tail. It watches the
Solana-ecosystem market on CoinGecko, cross-checks the tokens that matter
against Solana onchain facts (mint/freeze authority, holder concentration),
scores them with a transparent rule set, flags cross-sectional anomalies,
and writes a briefing where **every figure is traceable to the exact API
call that produced it**. It never trades and never signs anything; signals
are paper-only, with an honest fee-aware backtest.

Built for the Superteam Earn × CoinGecko **Long Tail: AI Agents** hackathon
track (build window 1–15 Dec 2026). New project, built during the hackathon.

![Live briefing — ranked Solana-ecosystem watchlist with scores, verdicts and anomalies](docs/screenshot-briefing.png)

![Single-token due-diligence memo for Jupiter (JUP): turnover, momentum, mint/freeze authority](docs/screenshot-token-memo.png)

![Paper backtest on Solana: momentum rule vs buy-and-hold, fees and max drawdown shown](docs/screenshot-backtest.png)

*Screenshots rendered from the captured real output in `examples/`
(`docs/make_screenshots.py`); market data: Powered by CoinGecko API.*

## The problem

Solana has 51M+ onchain tokens. A human cannot tell, in the 60 seconds
before aping, whether a token has real turnover, a live mint authority that
can inflate supply, a freeze authority, or 80% of supply in ten wallets.
Dashboards show numbers; nobody writes the memo. LongTail Scout writes the
memo, on a schedule, with sources.

## What it does

| Command | What the agent does |
|---|---|
| `brief` | Ranks the top Solana-ecosystem tokens (CoinGecko category markets), enriches the top N with Solana RPC authority/holder checks, scores + verdicts each, detects anomalies, emits a cited markdown briefing |
| `token <MINT>` | Due-diligence memo for one Solana mint: CoinGecko contract record + onchain authority/concentration |
| `watch` | Autonomous loop: re-scans on an interval, alerts on ≥5% moves and anomalies, prints top scores |
| `backtest <coin-id>` | Paper momentum rule (long/flat, 7d lookback) on CoinGecko history, fees per switch, vs buy-and-hold, max drawdown |

Scoring is deliberately transparent (no black-box ML): turnover quality,
multi-timeframe momentum alignment, size, authority risk, holder
concentration — each component explained in plain text in the briefing.
Missing data lowers confidence and is reported as missing, never invented.

## How CoinGecko API is used

CoinGecko is the core data layer; remove it and there is no product.

- `GET /coins/markets?category=solana-ecosystem&price_change_percentage=1h,24h,7d`
  — the ecosystem universe, prices, market caps, volumes, momentum.
- `GET /coins/solana/contract/{mint}` — per-token record by Solana mint.
- `GET /coins/{id}` — resolves a coin to its Solana contract address.
- `GET /coins/{id}/market_chart` — history for the paper backtest.
- `GET /onchain/networks/solana/tokens/{mint}/pools` — DEX pool depth
  (Analyst/Pro key; client method included, used when a key is present).
- `GET /search/trending` — trending context (client method included).

Works keyless on the public API (rate-limited, with 429 backoff). Set
`COINGECKO_API_KEY` to switch to `pro-api.coingecko.com` with the
`x-cg-pro-api-key` header — that's how the complimentary hackathon Analyst
plan plugs in. **Verified live on 14 Dec 2026** with the Analyst key:
`/api/v3/ping`, the Solana-ecosystem markets call, and the Analyst-gated
`/onchain/networks/solana/tokens/{mint}/pools` endpoint all returned
HTTP 200 (capture summary in `examples/analyst-verification.md`). Data is
attributed in every output ("Powered by CoinGecko API" + per-figure
source URLs with fetch timestamps).

## How Solana is used

Solana is the subject *and* a data source:

- The universe is the Solana ecosystem; tokens are identified by Solana mint.
- Read-only Solana JSON-RPC (`getAccountInfo`, `getTokenSupply`,
  `getTokenLargestAccounts`) verifies mint authority, freeze authority and
  top-10 holder concentration directly onchain — the rug-risk facts a price
  API alone can't settle.
- No wallet connection or signing by design: this is a research/monitoring
  agent (explicitly welcome in the track FAQ). Paper signals only.

## Setup

Requirements: Python 3.10+. **Zero third-party dependencies** (stdlib only).

```bash
git clone <this-repo> && cd superteam-longtail
cp .env.example .env        # optional; keyless works
python3 -m scout.cli brief --top 15            # live briefing
python3 -m scout.cli token JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN
python3 -m scout.cli backtest solana --days 90
python3 -m scout.cli watch --interval 900 --rounds 4
python3 -m scout.cli brief --sample            # offline SAMPLE demo
python3 -m unittest discover -s tests -v       # tests
```

Environment variables (see `.env.example`): `COINGECKO_API_KEY` (optional),
`SOLANA_RPC_URL` (optional, defaults to public mainnet-beta).

## Demo

`docs/demo-video-script.md` has the ≤3-minute script and shot list.
`examples/` holds captured real output from a live run.

## Honesty notes

- `--sample` output is bannered SAMPLE DATA and uses labelled fixtures; it
  is never presented as live results.
- The backtest is a paper rule with fees and drawdown shown; it does not
  promise profits.
- Briefings are research, not financial advice.

## License

MIT
