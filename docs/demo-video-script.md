# Demo video script — LongTail Scout (≤3:00)

Format: screen recording + voiceover. 1080p, terminal font ≥16pt.
Rule: show real live output only. If CoinGecko rate-limits during recording,
say so on camera and show `examples/` captured output — never fake a run.

## Shot list

**0:00–0:25 — Hook (face or title card + briefing on screen)**
"Solana has tens of millions of tokens. Before you ape, you need sixty
seconds of due diligence: real turnover? Live mint authority? Ten wallets
holding everything? LongTail Scout is an agent that writes that memo for
you, with every number sourced."

**0:25–1:10 — Live briefing**
Run: `python3 -m scout.cli brief --top 15`
Narrate the ranked table, then one token's "Why" section: turnover ratio,
momentum alignment, authority status. Point at the Sources list:
"Every figure links to the exact CoinGecko call and timestamp. Nothing
invented — missing data is labelled missing."

**1:10–1:50 — Single-token due diligence**
Run: `python3 -m scout.cli token <a real Solana mint, e.g. JUP>`
Show mint/freeze authority + top-10 holder share pulled live from Solana
RPC next to CoinGecko market data. "Price APIs tell you what; the chain
tells you whether it can be rugged."

**1:50–2:25 — Autonomous watch + honest backtest**
Run: `python3 -m scout.cli watch --interval 60 --rounds 2` (alerts/anomalies),
then `python3 -m scout.cli backtest solana --days 90`.
"Paper only. Fees and drawdown shown. It will tell you when the rule
loses to buy-and-hold — that's the point of a grounded agent."

**2:25–3:00 — Close**
Architecture slide (CoinGecko core → scoring → Solana RPC checks → cited
briefing), setup in one command, zero dependencies, Analyst key plugs in
via env var. "Built for Long Tail. Data by CoinGecko, truth by Solana."

## Recording checklist
- [x] Fresh live run captured in `examples/` as backup (11 Dec 2026 13:36 UTC)
- [ ] No API key visible anywhere on screen or in terminal history
- [ ] Upload YouTube/Loom/X, viewable by anyone with the link
- [x] 3 screenshots saved to `docs/` for the README (briefing, token memo, backtest)
