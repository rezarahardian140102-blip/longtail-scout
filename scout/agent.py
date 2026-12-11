"""Agent brain: scoring, anomaly detection, briefing, paper-signal backtest.

Design rule (from the track brief): every number in a briefing is traceable
to a fetched payload. The agent never invents a figure; missing data is
reported as missing and lowers confidence instead of being filled in.
"""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass, field


# ---------------------------------------------------------------- scoring
@dataclass
class TokenSnapshot:
    coin_id: str
    symbol: str
    name: str
    price_usd: float | None = None
    market_cap: float | None = None
    volume_24h: float | None = None
    change_1h: float | None = None
    change_24h: float | None = None
    change_7d: float | None = None
    mint: str | None = None
    mint_authority: str | None = "unknown"   # None = revoked (good)
    freeze_authority: str | None = "unknown"
    top10_holder_share: float | None = None  # 0..1
    sources: list[str] = field(default_factory=list)


@dataclass
class Assessment:
    snap: TokenSnapshot
    score: float                 # 0..100, higher = healthier / more interesting
    verdict: str                 # WATCH / CAUTION / AVOID / INSUFFICIENT_DATA
    reasons: list[str] = field(default_factory=list)
    risks: list[str] = field(default_factory=list)


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def assess(s: TokenSnapshot) -> Assessment:
    """Transparent rule-based score. Each component is explained in text."""
    reasons: list[str] = []
    risks: list[str] = []
    parts: list[tuple[float, float]] = []  # (weight, 0..1 sub-score)

    # Liquidity / tradability: 24h volume relative to market cap.
    if s.volume_24h and s.market_cap:
        ratio = s.volume_24h / s.market_cap
        parts.append((0.30, _clamp(ratio / 0.25)))
        reasons.append(
            f"24h volume ${s.volume_24h:,.0f} is {ratio:.1%} of market cap "
            f"${s.market_cap:,.0f} (healthy turnover >= ~10%).")
        if ratio < 0.01:
            risks.append("Very thin turnover (<1% of mcap/day): exits may slip badly.")
    elif s.volume_24h:
        parts.append((0.30, _clamp(math.log10(max(s.volume_24h, 1)) / 8)))
        reasons.append(f"24h volume ${s.volume_24h:,.0f}; market cap unknown.")

    # Momentum quality: reward steady multi-timeframe strength, penalise
    # one-hour verticals that usually mean-revert / are manipulated.
    if s.change_24h is not None and s.change_7d is not None:
        aligned_up = s.change_24h > 0 and s.change_7d > 0
        aligned_down = s.change_24h < 0 and s.change_7d < 0
        mag = _clamp(abs(s.change_7d) / 50.0)
        if aligned_up:
            parts.append((0.25, 0.55 + 0.45 * mag))
            label = "aligned uptrend"
        elif aligned_down:
            parts.append((0.25, 0.45 - 0.35 * mag))
            label = "aligned downtrend"
        else:
            parts.append((0.25, 0.35))
            label = "conflicting timeframes"
        reasons.append(
            f"Momentum 24h {s.change_24h:+.1f}%, 7d {s.change_7d:+.1f}% "
            f"({label}).")
    if s.change_1h is not None and abs(s.change_1h) > 15:
        risks.append(f"1h move {s.change_1h:+.1f}% is vertical; "
                     "treat any signal as high-risk until it cools.")

    # Size: long-tail is fine, dust is not.
    if s.market_cap:
        parts.append((0.15, _clamp((math.log10(s.market_cap) - 5) / 4)))
        reasons.append(f"Market cap ${s.market_cap:,.0f}.")

    # Onchain authority risk (Solana RPC facts).
    auth_score, auth_notes = 1.0, []
    if s.mint_authority not in (None, "unknown"):
        auth_score -= 0.6
        risks.append("Mint authority is still live: supply can be inflated.")
    elif s.mint_authority is None:
        auth_notes.append("mint authority revoked")
    if s.freeze_authority not in (None, "unknown"):
        auth_score -= 0.4
        risks.append("Freeze authority is still live: holders can be frozen.")
    elif s.freeze_authority is None:
        auth_notes.append("freeze authority revoked")
    if auth_notes:
        reasons.append("Solana onchain: " + ", ".join(auth_notes) + ".")
    if s.mint_authority != "unknown" or s.freeze_authority != "unknown":
        parts.append((0.20, _clamp(auth_score)))

    # Holder concentration (Solana RPC largest accounts).
    if s.top10_holder_share is not None:
        parts.append((0.10, _clamp(1 - max(0.0, s.top10_holder_share - 0.3) / 0.5)))
        reasons.append(f"Top-10 token accounts hold "
                       f"{s.top10_holder_share:.1%} of supply.")
        if s.top10_holder_share > 0.6:
            risks.append("Top-10 concentration >60%: a few wallets can dump the book.")

    if not parts:
        return Assessment(s, 0.0, "INSUFFICIENT_DATA", reasons,
                          risks + ["No usable market data returned."])
    total_w = sum(w for w, _ in parts)
    score = 100.0 * sum(w * v for w, v in parts) / total_w
    if risks and score < 45:
        verdict = "AVOID"
    elif score >= 65 and not risks:
        verdict = "WATCH"
    elif score >= 45:
        verdict = "CAUTION"
    else:
        verdict = "AVOID"
    return Assessment(s, round(score, 1), verdict, reasons, risks)


# ------------------------------------------------------------- anomalies
def detect_anomalies(snaps: list[TokenSnapshot]) -> list[str]:
    """Cross-sectional outliers within the Solana ecosystem snapshot."""
    notes: list[str] = []
    moves = [s.change_24h for s in snaps if s.change_24h is not None]
    if len(moves) >= 8:
        med = statistics.median(moves)
        mad = statistics.median([abs(m - med) for m in moves]) or 1.0
        for s in snaps:
            if s.change_24h is None:
                continue
            z = 0.6745 * (s.change_24h - med) / mad
            if abs(z) >= 3.5:
                notes.append(
                    f"{s.symbol.upper()} 24h {s.change_24h:+.1f}% is a "
                    f"cross-sectional outlier (robust z={z:+.1f} vs ecosystem "
                    f"median {med:+.1f}%). Ask: news, listing, or manipulation?")
    vols = [(s.symbol, s.volume_24h / s.market_cap)
            for s in snaps if s.volume_24h and s.market_cap]
    for sym, ratio in vols:
        if ratio > 1.0:
            notes.append(f"{sym.upper()} turned over {ratio:.0%} of its market "
                         "cap in 24h — churn or wash-trading signature.")
    return notes


# --------------------------------------------------------------- briefing
def briefing(assessments: list[Assessment], anomalies: list[str],
             generated_at: str, live: bool = True) -> str:
    ranked = sorted(assessments, key=lambda a: a.score, reverse=True)
    lines = [
        "# LongTail Scout — Solana ecosystem briefing",
        "",
        f"Generated {generated_at} UTC · Data: CoinGecko API + Solana RPC"
        + ("" if live else " · **SAMPLE DATA (offline demo)**"),
        "",
        "Paper research only. Not financial advice. No funds are moved.",
        "",
        "## Ranked watchlist",
        "",
        "| # | Token | Price (USD) | 24h | 7d | Score | Verdict |",
        "|---|-------|-------------|-----|----|-------|---------|",
    ]
    for i, a in enumerate(ranked, 1):
        s = a.snap
        fmt = lambda v, f: (f.format(v) if v is not None else "n/a")
        lines.append(
            f"| {i} | {s.name} ({s.symbol.upper()}) | "
            f"{fmt(s.price_usd, '${:,.6g}')} | {fmt(s.change_24h, '{:+.1f}%')} | "
            f"{fmt(s.change_7d, '{:+.1f}%')} | {a.score:.0f} | {a.verdict} |")
    lines += ["", "## Why (every figure traceable to the sources below)", ""]
    for a in ranked:
        lines.append(f"### {a.snap.name} ({a.snap.symbol.upper()}) — "
                     f"{a.verdict}, score {a.score:.0f}/100")
        lines += [f"- {r}" for r in a.reasons]
        lines += [f"- ⚠ {r}" for r in a.risks]
        if a.snap.mint:
            lines.append(f"- Solana mint: `{a.snap.mint}`")
        lines.append("")
    lines += ["## Anomalies worth a human look", ""]
    lines += [f"- {n}" for n in anomalies] or ["- None detected in this snapshot."]
    lines += ["", "## Sources", ""]
    seen: list[str] = []
    for a in ranked:
        for src in a.snap.sources:
            if src not in seen:
                seen.append(src)
    lines += [f"- {s}" for s in seen]
    lines += ["", "Powered by CoinGecko API. Solana onchain checks via JSON-RPC."]
    return "\n".join(lines) + "\n"


# ------------------------------------------------- paper-signal backtest
def momentum_backtest(prices: list[float], lookback: int = 7,
                      fee_bps: float = 25.0) -> dict:
    """Long/flat paper rule: hold when trailing `lookback`-day return > 0.

    Deliberately simple and honest: fees charged on every switch, no
    leverage, no look-ahead (signal uses closes up to t-1).
    """
    if len(prices) <= lookback + 1:
        return {"error": "not enough price history", "points": len(prices)}
    equity, position, switches = 1.0, 0, 0
    fee = fee_bps / 10_000.0
    curve = [1.0]
    for t in range(lookback, len(prices)):
        signal = 1 if prices[t - 1] > prices[t - 1 - lookback] else 0
        if signal != position:
            equity *= (1 - fee)
            switches += 1
            position = signal
        if position:
            equity *= prices[t] / prices[t - 1]
        curve.append(equity)
    buy_hold = prices[-1] / prices[lookback]
    peak, max_dd = curve[0], 0.0
    for v in curve:
        peak = max(peak, v)
        max_dd = min(max_dd, v / peak - 1)
    return {
        "points": len(prices), "lookback_days": lookback,
        "fee_bps_per_switch": fee_bps, "switches": switches,
        "strategy_return_pct": round((equity - 1) * 100, 2),
        "buy_hold_return_pct": round((buy_hold - 1) * 100, 2),
        "max_drawdown_pct": round(max_dd * 100, 2),
        "note": "Paper only; past momentum does not predict future returns.",
    }
