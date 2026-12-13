"""Market and wallet data providers (DexScreener + Solana JSON-RPC)."""
import asyncio
import logging
from dataclasses import dataclass

import httpx

log = logging.getLogger(__name__)


@dataclass
class TokenStats:
    mint: str
    symbol: str
    price: float
    market_cap: float
    volume_24h: float
    liquidity: float


class DexScreener:
    """Batch token stats from the public DexScreener API (no key required)."""

    def __init__(self, client: httpx.AsyncClient, base_url: str):
        self.client = client
        self.base_url = base_url

    async def get_tokens(self, mints: list[str]) -> dict[str, TokenStats]:
        out: dict[str, TokenStats] = {}
        for i in range(0, len(mints), 30):
            chunk = mints[i:i + 30]
            data = await self._with_retry(chunk)
            for pair in data.get("pairs") or []:
                token = self._token_of(pair, chunk)
                if token is None:
                    continue
                stats = self._parse(token, pair)
                previous = out.get(token)
                if previous is None or stats.liquidity > previous.liquidity:
                    out[token] = stats
        return out

    async def _with_retry(self, chunk: list[str], attempts: int = 3) -> dict:
        url = f"{self.base_url}/{','.join(chunk)}"
        delay = 1.0
        for attempt in range(1, attempts + 1):
            try:
                resp = await self.client.get(url)
                if resp.status_code == 429:
                    raise httpx.HTTPStatusError("rate limited", request=resp.request,
                                               response=resp)
                resp.raise_for_status()
                return resp.json()
            except (httpx.HTTPError, ValueError) as exc:
                if attempt == attempts:
                    log.warning("dexscreener failed for %d mints: %s", len(chunk), exc)
                    return {}
                await asyncio.sleep(delay)
                delay *= 2
        return {}

    @staticmethod
    def _token_of(pair: dict, chunk: list[str]):
        base = (pair.get("baseToken") or {}).get("address")
        quote = (pair.get("quoteToken") or {}).get("address")
        for candidate in (base, quote):
            if candidate in chunk:
                return candidate
        return None

    @staticmethod
    def _parse(mint: str, pair: dict) -> TokenStats:
        def num(value):
            try:
                return float(value)
            except (TypeError, ValueError):
                return 0.0

        return TokenStats(
            mint=mint,
            symbol=str((pair.get("baseToken") or {}).get("symbol", mint[:6])),
            price=num(pair.get("priceUsd")),
            market_cap=num(pair.get("marketCap") or pair.get("fdv")),
            volume_24h=num((pair.get("volume") or {}).get("h24")),
            liquidity=num((pair.get("liquidity") or {}).get("usd")),
        )


class SolanaRPC:
    """Minimal Solana JSON-RPC client for public wallet activity."""

    def __init__(self, client: httpx.AsyncClient, url: str):
        self.client = client
        self.url = url
        self._lock = asyncio.Lock()

    async def get_signatures(self, address: str, limit: int = 5) -> list[dict]:
        payload = {
            "jsonrpc": "2.0", "id": 1,
            "method": "getSignaturesForAddress",
            "params": [address, {"limit": limit}],
        }
        async with self._lock:
            for attempt in range(3):
                try:
                    resp = await self.client.post(self.url, json=payload)
                    resp.raise_for_status()
                    body = resp.json()
                    if "error" in body:
                        raise RuntimeError(body["error"].get("message", "rpc error"))
                    return body.get("result") or []
                except (httpx.HTTPError, ValueError, RuntimeError) as exc:
                    if attempt == 2:
                        log.warning("rpc signatures failed for %s: %s", address, exc)
                        return []
                    await asyncio.sleep(1.5 * (attempt + 1))
        return []
