import asyncio

import httpx

from solalert.providers import DexScreener, SolanaRPC

MINT = "So11111111111111111111111111111111111111112"


def dexscreener_handler(request: httpx.Request) -> httpx.Response:
    assert MINT in str(request.url)
    return httpx.Response(200, json={"pairs": [
        {"baseToken": {"address": MINT, "symbol": "SOL"}, "priceUsd": "123.45",
         "marketCap": "1000000", "volume": {"h24": "5000"}, "liquidity": {"usd": "900"}},
        {"baseToken": {"address": MINT, "symbol": "SOL"}, "priceUsd": "123.50",
         "marketCap": "1100000", "volume": {"h24": "6000"}, "liquidity": {"usd": "1900"}},
    ]})


def test_dexscreener_picks_deepest_pair():
    async def run():
        client = httpx.AsyncClient(transport=httpx.MockTransport(dexscreener_handler))
        stats = await DexScreener(client, "https://api.dexscreener.com/latest/dex/tokens").get_tokens([MINT])
        await client.aclose()
        return stats

    stats = asyncio.run(run())
    token = stats[MINT]
    assert token.symbol == "SOL"
    assert token.price == 123.50          # deepest pair wins
    assert token.market_cap == 1_100_000
    assert token.volume_24h == 6000


def rpc_handler(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"jsonrpc": "2.0", "id": 1,
                                    "result": [{"signature": "sigA", "slot": 1, "err": None}]})


def test_solana_rpc_signatures():
    async def run():
        client = httpx.AsyncClient(transport=httpx.MockTransport(rpc_handler))
        sigs = await SolanaRPC(client, "https://rpc.invalid").get_signatures("wallet")
        await client.aclose()
        return sigs

    sigs = asyncio.run(run())
    assert sigs and sigs[0]["signature"] == "sigA"


def test_dexscreener_survives_http_error():
    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(500))
        client = httpx.AsyncClient(transport=transport)
        stats = await DexScreener(client, "https://api.dexscreener.com/latest/dex/tokens").get_tokens([MINT])
        await client.aclose()
        return stats

    assert asyncio.run(run()) == {}
