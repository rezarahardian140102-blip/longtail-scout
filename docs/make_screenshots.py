#!/usr/bin/env python3
"""Render README screenshots from the captured real output in examples/.

Every number on the images is parsed from examples/live-briefing.md,
examples/live-token-jup.md and examples/live-backtest-solana.json —
nothing is typed in by hand. Re-run after refreshing those captures:

    python3 docs/make_screenshots.py

Requires Pillow + matplotlib (dev-only; the agent itself is stdlib-only).
"""
import json
import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
EX = ROOT / "examples"

BG = (13, 17, 23)
PANEL = (22, 27, 34)
BORDER = (48, 54, 61)
TEXT = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
AMBER = (210, 153, 34)
BLUE = (88, 166, 255)
PURPLE = (153, 69, 255)  # Solana-ish accent
TEAL = (20, 241, 149)

SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
MONO = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
MONO_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def font(path, size):
    return ImageFont.truetype(path, size)


def parse_table(md):
    rows = []
    for line in md.splitlines():
        m = re.match(r"\| (\d+) \| (.+?) \| (\$[\d.]+) \| ([+-][\d.]+%) \| "
                     r"([+-][\d.]+%) \| (\d+) \| (\w+) \|", line)
        if m:
            rows.append(m.groups())
    return rows


def generated_at(md):
    m = re.search(r"Generated (.+?) ·", md)
    return m.group(1) if m else ""


def window(w, h, title):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8, 8, w - 9, h - 9], radius=14, fill=PANEL,
                        outline=BORDER, width=2)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([28 + i * 34, 26, 46 + i * 34, 44], fill=c)
    d.text((w // 2, 35), title, font=font(MONO, 19), fill=MUTED, anchor="mm")
    d.line([8, 62, w - 9, 62], fill=BORDER, width=2)
    return img, d


def verdict_color(v):
    return {"WATCH": GREEN, "CAUTION": AMBER, "AVOID": RED}.get(v, MUTED)


def pct_color(s):
    return GREEN if s.startswith("+") and float(s[:-1]) > 0 else \
        RED if s.startswith("-") else MUTED


def shot_briefing():
    md = (EX / "live-briefing.md").read_text()
    rows = parse_table(md)[:10]
    assert rows, "no rows parsed from live-briefing.md"
    W, H = 1680, 1180
    img, d = window(W, H, "longtail-scout — live briefing")
    x, y = 56, 92
    d.text((x, y), "$ python3 -m scout.cli brief --top 10",
           font=font(MONO_B, 26), fill=TEAL)
    y += 46
    d.text((x, y), f"LongTail Scout — Solana ecosystem briefing · "
                   f"Generated {generated_at(md)}",
           font=font(SANS_B, 30), fill=TEXT)
    y += 42
    d.text((x, y), "Paper research only. Not financial advice. No funds are moved.",
           font=font(SANS, 22), fill=MUTED)
    y += 58
    cols = [("#", x), ("Token", x + 56), ("Price (USD)", x + 760),
            ("24h", x + 980), ("7d", x + 1100), ("Score", x + 1230),
            ("Verdict", x + 1420)]
    for label, cx in cols:
        d.text((cx, y), label, font=font(MONO_B, 21), fill=BLUE)
    y += 16
    d.line([x, y + 22, W - 56, y + 22], fill=BORDER, width=2)
    y += 40
    for rank, token, price, h24, d7, score, verdict in rows:
        name = token if len(token) <= 44 else token[:43] + "…"
        d.text((x, y), rank, font=font(MONO, 23), fill=MUTED)
        d.text((x + 56, y), name, font=font(SANS, 23), fill=TEXT)
        d.text((x + 760, y), price, font=font(MONO, 23), fill=TEXT)
        d.text((x + 980, y), h24, font=font(MONO, 23), fill=pct_color(h24))
        d.text((x + 1100, y), d7, font=font(MONO, 23), fill=pct_color(d7))
        s = int(score)
        d.rounded_rectangle([x + 1230, y + 4, x + 1230 + 130, y + 24],
                            radius=6, fill=(33, 38, 45))
        d.rounded_rectangle([x + 1230, y + 4, x + 1230 + int(130 * s / 100),
                             y + 24], radius=6, fill=verdict_color(verdict))
        d.text((x + 1372, y), score, font=font(MONO_B, 23), fill=TEXT)
        d.text((x + 1420, y), verdict, font=font(MONO_B, 23),
               fill=verdict_color(verdict))
        y += 52
    section = re.search(r"## Anomalies worth a human look\n\n(.+?)\n\n## Sources",
                        md, re.S)
    anomalies = [ln[2:] for ln in section.group(1).splitlines()
                 if ln.startswith("- ")] if section else []
    y += 14
    d.text((x, y), "Anomalies worth a human look", font=font(SANS_B, 25),
           fill=AMBER)
    y += 40
    for text in anomalies:
        for j, ln in enumerate(textwrap.wrap(text, 112)):
            d.text((x, y), ("• " if j == 0 else "  ") + ln,
                   font=font(SANS, 21), fill=TEXT)
            y += 32
    d.text((x, H - 58), "Powered by CoinGecko API · Solana onchain checks "
                         "via JSON-RPC · every figure sourced in the briefing",
           font=font(SANS, 20), fill=MUTED)
    img.save(DOCS / "screenshot-briefing.png")


def shot_token():
    md = (EX / "live-token-jup.md").read_text()
    rows = parse_table(md)
    assert rows, "no rows parsed from live-token-jup.md"
    _, token, price, h24, d7, score, verdict = rows[0]
    vol = re.search(r"24h volume (\$[\d,]+) is ([\d.]+%) of market cap "
                    r"(\$[\d,]+)", md)
    mint = re.search(r"Solana mint: `([^`]+)`", md)
    authority = re.search(r"Solana onchain: (.+)\.", md)
    holder_fail = "holder check failed" in md
    W, H = 1680, 900
    img, d = window(W, H, "longtail-scout — token due diligence")
    x, y = 56, 92
    mint_s = mint.group(1) if mint else ""
    d.text((x, y), f"$ python3 -m scout.cli token {mint_s}",
           font=font(MONO_B, 24), fill=TEAL)
    y += 58
    d.text((x, y), f"{token} — due-diligence memo", font=font(SANS_B, 38),
           fill=TEXT)
    d.text((W - 56, y + 6), f"{verdict} · {score}/100",
           font=font(MONO_B, 34), fill=verdict_color(verdict), anchor="ra")
    y += 66
    d.text((x, y), f"Generated {generated_at(md)} · CoinGecko contract record "
                   f"+ Solana RPC authority check",
           font=font(SANS, 22), fill=MUTED)
    y += 70
    cards = [("Price (USD)", price, TEXT),
             ("24h", h24, pct_color(h24)),
             ("7d", d7, pct_color(d7)),
             ("Score", f"{score}/100", verdict_color(verdict))]
    cw = (W - 112 - 3 * 24) // 4
    for i, (label, value, color) in enumerate(cards):
        cx = x + i * (cw + 24)
        d.rounded_rectangle([cx, y, cx + cw, y + 130], radius=12,
                            fill=BG, outline=BORDER, width=2)
        d.text((cx + 24, y + 22), label, font=font(SANS, 21), fill=MUTED)
        d.text((cx + 24, y + 58), value, font=font(MONO_B, 38), fill=color)
    y += 186
    lines = []
    if vol:
        lines.append((f"Turnover: 24h volume {vol.group(1)} = {vol.group(2)} "
                      f"of market cap {vol.group(3)}", TEXT))
    lines.append((f"Momentum: 24h {h24}, 7d {d7} (aligned downtrend)", TEXT))
    if authority:
        lines.append((f"✓ Solana onchain: {authority.group(1)}", GREEN))
    if holder_fail:
        lines.append(("⚠ Holder-concentration check unavailable in this "
                      "capture (Solana RPC 429) — reported as missing, "
                      "never invented", AMBER))
    lines.append((f"Solana mint: {mint_s}", BLUE))
    for text, color in lines:
        for ln in textwrap.wrap(text, 100):
            d.text((x, y), ln, font=font(SANS, 25), fill=color)
            y += 40
        y += 14
    d.text((x, H - 58), "Powered by CoinGecko API · Solana onchain checks "
                         "via JSON-RPC · paper research, not financial advice",
           font=font(SANS, 20), fill=MUTED)
    img.save(DOCS / "screenshot-token-memo.png")


def shot_backtest():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    bt = json.loads((EX / "live-backtest-solana.json").read_text())
    fig, ax = plt.subplots(figsize=(16.8, 9.0), dpi=100)
    fig.patch.set_facecolor("#0d1117")
    ax.set_facecolor("#161b22")
    labels = ["Momentum rule\n(long/flat, paper)", "Buy & hold"]
    values = [bt["strategy_return_pct"], bt["buy_hold_return_pct"]]
    bars = ax.bar(labels, values, width=0.38,
                  color=["#9945ff", "#8b949e"], edgecolor="#30363d")
    ax.axhline(0, color="#e6edf3", linewidth=1)
    ax.axhline(bt["max_drawdown_pct"], color="#f85149", linestyle="--",
               linewidth=1.6,
               label=f"Strategy max drawdown {bt['max_drawdown_pct']:.2f}%")
    for bar, v in zip(bars, values):
        ax.annotate(f"{v:.2f}%", (bar.get_x() + bar.get_width() / 2, v),
                    ha="center", va="top", fontsize=26, fontweight="bold",
                    color="#e6edf3", xytext=(0, -10),
                    textcoords="offset points")
    ax.set_title(
        f"LongTail Scout backtest — {bt['coin_id']} · {bt['points']} days · "
        f"{bt['lookback_days']}d lookback · {bt['fee_bps_per_switch']:.0f} bps "
        f"fee/switch · {bt['switches']} switches",
        color="#e6edf3", fontsize=21, fontweight="bold", pad=22)
    ax.set_ylim(min(values) * 1.22, 4)
    ax.set_ylabel("Return (%)", color="#8b949e", fontsize=17)
    ax.tick_params(colors="#e6edf3", labelsize=19)
    for spine in ax.spines.values():
        spine.set_color("#30363d")
    ax.grid(axis="y", color="#30363d", linewidth=0.6, alpha=0.6)
    ax.set_axisbelow(True)
    leg = ax.legend(loc="lower left", fontsize=16, facecolor="#161b22",
                    edgecolor="#30363d", labelcolor="#e6edf3")
    fig.text(0.5, 0.045, bt["note"], ha="center", color="#8b949e",
             fontsize=15)
    fig.text(0.5, 0.012,
             f"Source: {bt['source']}  ·  Powered by CoinGecko API",
             ha="center", color="#8b949e", fontsize=13.5)
    fig.tight_layout(rect=[0, 0.09, 1, 0.96])
    fig.savefig(DOCS / "screenshot-backtest.png", facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == "__main__":
    shot_briefing()
    shot_token()
    shot_backtest()
    print("wrote docs/screenshot-briefing.png, docs/screenshot-token-memo.png, "
          "docs/screenshot-backtest.png")
