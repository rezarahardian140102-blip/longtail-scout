"""Clearly-labelled SAMPLE snapshot for offline demos/tests.

These figures are illustrative fixtures, NOT live market data and NOT
results. The CLI only uses them with --sample and banners every output.
Live mode (default) always fetches CoinGecko + Solana RPC.
"""
from .agent import TokenSnapshot

SAMPLE = [
    TokenSnapshot(
        coin_id="solana", symbol="sol", name="Solana", price_usd=57.39,
        market_cap=31_000_000_000, volume_24h=2_400_000_000,
        change_1h=-0.4, change_24h=-5.0, change_7d=-11.2,
        mint="So11111111111111111111111111111111111111112",
        mint_authority=None, freeze_authority=None, top10_holder_share=0.18,
        sources=["SAMPLE fixture (offline demo)"]),
    TokenSnapshot(
        coin_id="jupiter-exchange-solana", symbol="jup", name="Jupiter",
        price_usd=0.21, market_cap=700_000_000, volume_24h=38_000_000,
        change_1h=0.8, change_24h=4.6, change_7d=9.8,
        mint="JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
        mint_authority=None, freeze_authority=None, top10_holder_share=0.34,
        sources=["SAMPLE fixture (offline demo)"]),
    TokenSnapshot(
        coin_id="sample-risky", symbol="risky", name="Sample Risky Token",
        price_usd=0.00042, market_cap=420_000, volume_24h=900,
        change_1h=38.0, change_24h=120.0, change_7d=-64.0,
        mint="11111111111111111111111111111111",
        mint_authority="SomeLiveAuthority1111111111111111111111",
        freeze_authority="SomeLiveAuthority1111111111111111111111",
        top10_holder_share=0.81,
        sources=["SAMPLE fixture (offline demo)"]),
]
