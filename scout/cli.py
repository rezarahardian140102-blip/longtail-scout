"""LongTail Scout CLI.

  python -m scout.cli brief [--top 15] [--sample] [--out briefing.md]
  python -m scout.cli token <SOLANA_MINT> [--sample]
  python -m scout.cli backtest <coingecko-coin-id> [--days 90]
  python -m scout.cli watch [--interval 900] [--rounds 4] [--sample]

Live mode needs no key (public CoinGecko, rate-limited). With
COINGECKO_API_KEY set (hackathon Analyst plan) it uses pro-api endpoints.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone

from .agent import (TokenSnapshot, assess, briefing, detect_anomalies,
                    momentum_backtest)
from .clients import CoinGecko, SolanaRPC


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def snapshot_from_market(row: dict, source: str) -> TokenSnapshot:
    return TokenSnapshot(
        coin_id=row.get("id", ""), symbol=row.get("symbol", "?"),
        name=row.get("name", "?"), price_usd=row.get("current_price"),
        market_cap=row.get("market_cap"), volume_24h=row.get("total_volume"),
        change_1h=row.get("price_change_percentage_1h_in_currency"),
        change_24h=row.get("price_change_percentage_24h_in_currency",
                            row.get("price_change_percentage_24h")),
        change_7d=row.get("price_change_percentage_7d_in_currency"),
        sources=[source])


def enrich_onchain(snap: TokenSnapshot, rpc: SolanaRPC) -> TokenSnapshot:
    """Add Solana authority + holder-concentration facts for a mint."""
    if not snap.mint:
        return snap
    try:
        info = rpc.mint_account(snap.mint)
        parsed = (info.data or {}).get("value", {}).get("data", {}).get("parsed", {})
        mint_info = parsed.get("info", {})
        snap.mint_authority = mint_info.get("mintAuthority")
        snap.freeze_authority = mint_info.get("freezeAuthority")
        snap.sources.append(info.source_url)
    except Exception as e:
        snap.sources.append(f"Solana RPC mint check failed: {e}")
    try:
        supply = rpc.token_supply(snap.mint).data["value"]["uiAmount"]
        largest = rpc.largest_accounts(snap.mint)
        top = sum(a.get("uiAmount") or 0 for a in (largest.data or {}).get("value", []))
        if supply:
            snap.top10_holder_share = min(1.0, top / supply)
        snap.sources.append(largest.source_url)
    except Exception as e:
        snap.sources.append(f"Solana RPC holder check failed: {e}")
    return snap


def resolve_mint(cg: CoinGecko, snap: TokenSnapshot) -> str | None:
    """CoinGecko coin record -> Solana contract address, if listed."""
    try:
        res = cg._call(f"/coins/{snap.coin_id}",
                       {"localization": "false", "tickers": "false",
                        "market_data": "false", "community_data": "false",
                        "developer_data": "false"})
        platforms = (res.data or {}).get("platforms") or {}
        snap.sources.append(f"{res.source_url} @ {res.fetched_at}")
        return platforms.get("solana") or None
    except Exception:
        return None


def cmd_brief(args) -> int:
    if args.sample:
        from .sample_data import SAMPLE
        snaps, live = SAMPLE, False
    else:
        cg, rpc = CoinGecko(), SolanaRPC()
        res = cg.solana_ecosystem_markets(per_page=250)
        rows = res.data
        if not args.include_stables:
            # Category leaders are mostly stablecoins/wrapped majors; the
            # agent's job is the tradeable long tail, so filter them out.
            skip = {"usdt", "usdc", "usdg", "pyusd", "usds", "usde", "dai",
                    "wbtc", "cbbtc", "weth", "wsol", "link", "paxg", "xaut"}

            def stable_like(r):
                p = r.get("current_price") or 0
                ch = abs(r.get("price_change_percentage_7d_in_currency") or 0)
                return 0.9 <= p <= 1.2 and ch < 2.0

            rows = [r for r in rows
                    if (r.get("symbol") or "").lower() not in skip
                    and not stable_like(r)]
        snaps = [snapshot_from_market(r, f"{res.source_url} @ {res.fetched_at}")
                 for r in rows[:args.top]]
        for snap in snaps[:args.onchain]:
            snap.mint = resolve_mint(cg, snap)
            enrich_onchain(snap, rpc)
        live = True
    assessments = [assess(s) for s in snaps]
    text = briefing(assessments, detect_anomalies(snaps), _now(), live=live)
    print(text)
    if args.out:
        with open(args.out, "w") as f:
            f.write(text)
        print(f"[written to {args.out}]", file=sys.stderr)
    return 0


def cmd_token(args) -> int:
    cg, rpc = CoinGecko(), SolanaRPC()
    res = cg.coin_by_solana_contract(args.mint)
    d = res.data or {}
    md = d.get("market_data") or {}
    def pct(key):  # contract endpoint returns {currency: value} dicts
        v = md.get(key)
        return v.get("usd") if isinstance(v, dict) else v

    snap = TokenSnapshot(
        coin_id=d.get("id", ""), symbol=d.get("symbol", "?"),
        name=d.get("name", "?"),
        price_usd=(md.get("current_price") or {}).get("usd"),
        market_cap=(md.get("market_cap") or {}).get("usd"),
        volume_24h=(md.get("total_volume") or {}).get("usd"),
        change_1h=pct("price_change_percentage_1h_in_currency"),
        change_24h=pct("price_change_percentage_24h_in_currency"),
        change_7d=pct("price_change_percentage_7d_in_currency"),
        mint=args.mint, sources=[f"{res.source_url} @ {res.fetched_at}"])
    enrich_onchain(snap, rpc)
    a = assess(snap)
    print(briefing([a], [], _now(), live=True))
    return 0


def cmd_backtest(args) -> int:
    cg = CoinGecko()
    res = cg.market_chart(args.coin_id, days=args.days)
    prices = [p[1] for p in (res.data or {}).get("prices", [])]
    # Daily-close approximation: sample the series evenly to ~1 point/day.
    if len(prices) > args.days:
        step = len(prices) / args.days
        prices = [prices[int(i * step)] for i in range(args.days)]
    out = momentum_backtest(prices, lookback=args.lookback)
    out["coin_id"] = args.coin_id
    out["source"] = f"{res.source_url} @ {res.fetched_at}"
    print(json.dumps(out, indent=2))
    return 0


def cmd_watch(args) -> int:
    """Autonomous loop: re-brief on an interval, alert on big moves."""
    prev: dict[str, float] = {}
    for rnd in range(1, args.rounds + 1):
        if args.sample:
            from .sample_data import SAMPLE
            snaps = SAMPLE
        else:
            cg = CoinGecko()
            res = cg.solana_ecosystem_markets(per_page=20)
            snaps = [snapshot_from_market(r, res.source_url) for r in res.data]
        print(f"--- round {rnd} {_now()} UTC ---")
        for s in snaps:
            if s.price_usd and s.symbol in prev and prev[s.symbol]:
                move = (s.price_usd / prev[s.symbol] - 1) * 100
                if abs(move) >= args.alert_pct:
                    print(f"ALERT {s.symbol.upper()} moved {move:+.1f}% since "
                          f"last round (now ${s.price_usd:,.6g}). "
                          "Run `token <mint>` for a grounded memo.")
            if s.price_usd:
                prev[s.symbol] = s.price_usd
        for n in detect_anomalies(snaps):
            print("ANOMALY:", n)
        top = sorted((assess(s) for s in snaps),
                     key=lambda a: a.score, reverse=True)[:3]
        print("Top scores:", ", ".join(
            f"{a.snap.symbol.upper()} {a.score:.0f}/{a.verdict}" for a in top))
        if rnd < args.rounds:
            time.sleep(args.interval)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="longtail-scout",
                                description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("brief", help="Solana ecosystem briefing")
    b.add_argument("--top", type=int, default=15)
    b.add_argument("--onchain", type=int, default=5,
                   help="how many top tokens get Solana RPC checks")
    b.add_argument("--include-stables", action="store_true",
                   help="keep stablecoins/wrapped majors in the universe")
    b.add_argument("--sample", action="store_true",
                   help="offline SAMPLE data demo (bannered, not live)")
    b.add_argument("--out", help="also write briefing markdown to this path")
    b.set_defaults(fn=cmd_brief)

    t = sub.add_parser("token", help="due-diligence memo for one Solana mint")
    t.add_argument("mint")
    t.set_defaults(fn=cmd_token)

    bt = sub.add_parser("backtest", help="paper momentum backtest")
    bt.add_argument("coin_id")
    bt.add_argument("--days", type=int, default=90)
    bt.add_argument("--lookback", type=int, default=7)
    bt.set_defaults(fn=cmd_backtest)

    w = sub.add_parser("watch", help="autonomous monitoring loop")
    w.add_argument("--interval", type=int, default=900)
    w.add_argument("--rounds", type=int, default=4)
    w.add_argument("--alert-pct", type=float, default=5.0)
    w.add_argument("--sample", action="store_true")
    w.set_defaults(fn=cmd_watch)

    args = p.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
