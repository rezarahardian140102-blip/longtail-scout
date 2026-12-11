"""HTTP clients: CoinGecko (public or Analyst/Pro key) and Solana JSON-RPC.

Stdlib only. Every response is wrapped with source URL + fetch timestamp so
briefings can cite exactly where each number came from.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class FetchResult:
    data: object
    source_url: str
    fetched_at: str = field(default_factory=_now)
    live: bool = True


class HttpError(RuntimeError):
    def __init__(self, status: int, url: str, body: str = ""):
        super().__init__(f"HTTP {status} for {url}: {body[:200]}")
        self.status = status
        self.url = url


def _get_json(url: str, headers: dict | None = None, timeout: int = 30,
              retries: int = 2) -> FetchResult:
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                "Accept": "application/json",
                "User-Agent": "longtail-scout/1.0 (hackathon)",
                **(headers or {}),
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return FetchResult(json.loads(resp.read().decode()), url)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace") if e.fp else ""
            if e.code == 429 and attempt < retries:  # rate limited: back off
                time.sleep(5 * (attempt + 1))
                last = HttpError(e.code, url, body)
                continue
            raise HttpError(e.code, url, body) from e
        except Exception as e:  # timeouts / proxy hiccups
            last = e
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET failed after retries: {url} ({last})")


class CoinGecko:
    """CoinGecko REST client.

    No key  -> public api.coingecko.com (rate-limited, core endpoints).
    With key -> pro-api.coingecko.com + x-cg-pro-api-key header
                (hackathon Analyst plan: higher limits, onchain endpoints).
    Set COINGECKO_API_KEY in the environment. Never commit a real key.
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("COINGECKO_API_KEY") or None
        self.base = ("https://pro-api.coingecko.com/api/v3" if self.api_key
                     else "https://api.coingecko.com/api/v3")
        self.headers = {"x-cg-pro-api-key": self.api_key} if self.api_key else {}

    def _call(self, path: str, params: dict | None = None) -> FetchResult:
        url = self.base + path
        if params:
            url += "?" + urllib.parse.urlencode(params)
        return _get_json(url, self.headers)

    def ping(self) -> FetchResult:
        return self._call("/ping")

    def solana_ecosystem_markets(self, per_page: int = 50) -> FetchResult:
        """Top Solana-ecosystem coins by market cap, with 1h/24h/7d moves."""
        return self._call("/coins/markets", {
            "vs_currency": "usd",
            "category": "solana-ecosystem",
            "order": "market_cap_desc",
            "per_page": per_page,
            "page": 1,
            "price_change_percentage": "1h,24h,7d",
        })

    def coin_by_solana_contract(self, mint: str) -> FetchResult:
        """Full coin record for a Solana mint address."""
        return self._call(f"/coins/solana/contract/{mint}")

    def market_chart(self, coin_id: str, days: int = 30) -> FetchResult:
        return self._call(f"/coins/{coin_id}/market_chart",
                          {"vs_currency": "usd", "days": days})

    def trending(self) -> FetchResult:
        return self._call("/search/trending")

    def onchain_pools_for_token(self, mint: str) -> FetchResult:
        """DEX pools for a Solana token (Analyst/Pro onchain endpoint)."""
        return self._call(f"/onchain/networks/solana/tokens/{mint}/pools")


class SolanaRPC:
    """Minimal Solana JSON-RPC client (read-only).

    Default endpoint is the public mainnet-beta RPC; override with
    SOLANA_RPC_URL. Used for mint/freeze authority, supply and holder
    concentration — facts CoinGecko does not decide for you.
    """

    def __init__(self, url: str | None = None):
        self.url = url or os.environ.get(
            "SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")

    def _rpc(self, method: str, params: list) -> FetchResult:
        payload = json.dumps({"jsonrpc": "2.0", "id": 1,
                              "method": method, "params": params}).encode()
        req = urllib.request.Request(self.url, data=payload, headers={
            "Content-Type": "application/json",
            "User-Agent": "longtail-scout/1.0 (hackathon)",
        })
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode())
        if "error" in body:
            raise RuntimeError(f"Solana RPC {method} error: {body['error']}")
        return FetchResult(body.get("result"), f"{self.url}#{method}")

    def mint_account(self, mint: str) -> FetchResult:
        return self._rpc("getAccountInfo",
                         [mint, {"encoding": "jsonParsed"}])

    def token_supply(self, mint: str) -> FetchResult:
        return self._rpc("getTokenSupply", [mint])

    def largest_accounts(self, mint: str) -> FetchResult:
        return self._rpc("getTokenLargestAccounts", [mint])

    def recent_signatures(self, mint: str, limit: int = 20) -> FetchResult:
        return self._rpc("getSignaturesForAddress", [mint, {"limit": limit}])
