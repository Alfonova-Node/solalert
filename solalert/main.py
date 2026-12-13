"""Application entrypoint and the background polling loop."""
import asyncio
import html
import logging
import time

import httpx
from telegram import Bot
from telegram.constants import ParseMode
from telegram.ext import Application

from .alerts import crossed_above, fmt_price, fmt_usd, pct_change, pct_triggered
from .config import Config
from .handlers import register
from .providers import DexScreener, SolanaRPC
from .storage import Store

log = logging.getLogger(__name__)


async def _send(bot: Bot, chat_id: int, text: str) -> None:
    try:
        await bot.send_message(chat_id, text, parse_mode=ParseMode.HTML,
                               disable_web_page_preview=True)
    except Exception as exc:  # one broken chat must not stop the loop
        log.warning("send to %s failed: %s", chat_id, exc)


async def poll_once(app) -> None:
    store: Store = app.bot_data["store"]
    dex = DexScreener(app.bot_data["http"], app.bot_data["dexscreener_url"])
    rpc = SolanaRPC(app.bot_data["http"], app.bot_data["solana_rpc"])
    default_cooldown = app.bot_data["default_cooldown"]
    bot: Bot = app.bot

    watches = store.all_watches()
    mints = sorted({row["mint"] for row in watches})
    stats = await dex.get_tokens(mints) if mints else {}
    now = time.time()

    for row in watches:
        token = stats.get(row["mint"])
        if token is None:
            continue
        chat_id = row["chat_id"]
        settings = store.get_settings(chat_id, default_cooldown)
        old_price, old_mcap, old_vol = row["last_price"], row["last_mcap"], row["last_vol"]

        events = []
        if crossed_above(old_price, token.price, row["price_above"]):
            events.append(f"Price crossed {fmt_price(row['price_above'])}: "
                          f"now {fmt_price(token.price)}")
        if pct_triggered(old_price, token.price, row["pct_move"]):
            events.append(f"Price moved {pct_change(old_price, token.price):+.1f}% "
                          f"in one poll: now {fmt_price(token.price)}")
        if crossed_above(old_mcap, token.market_cap, row["mcap_above"]):
            events.append(f"Market cap crossed {fmt_usd(row['mcap_above'])}: "
                          f"now {fmt_usd(token.market_cap)}")
        if crossed_above(old_vol, token.volume_24h, row["vol_above"]):
            events.append(f"24h volume crossed {fmt_usd(row['vol_above'])}: "
                          f"now {fmt_usd(token.volume_24h)}")

        cooldown_ok = row["last_alert_at"] is None or now - row["last_alert_at"] >= settings["cooldown"]
        if events and not settings["muted"] and cooldown_ok:
            label = f" {html.escape(row['label'])}" if row["label"] else ""
            text = (f"<b>{html.escape(token.symbol)}</b>{label} "
                    f"<code>{html.escape(row['mint'])}</code>\n" + "\n".join(events))
            await _send(bot, chat_id, text)
            store.mark_alert(chat_id, row["mint"])

        store.update_market_state(chat_id, row["mint"], token.price,
                                  token.market_cap, token.volume_24h)

    for row in store.all_wallets():
        chat_id = row["chat_id"]
        settings = store.get_settings(chat_id, default_cooldown)
        signatures = await rpc.get_signatures(row["address"], limit=5)
        if not signatures:
            continue
        newest = signatures[0]["signature"]
        if row["last_sig"] is None:
            store.set_wallet_last_sig(chat_id, row["address"], newest)
            continue
        fresh = []
        for sig in signatures:
            if sig["signature"] == row["last_sig"]:
                break
            fresh.append(sig)
        if fresh and not settings["muted"]:
            label = f" {html.escape(row['label'])}" if row["label"] else ""
            lines = [f"<b>Wallet activity</b>{label} "
                     f"<code>{html.escape(row['address'][:8])}…</code>"]
            for sig in reversed(fresh[:3]):
                status = "failed" if sig.get("err") else "ok"
                lines.append(f"• <a href=\"https://solscan.io/tx/{sig['signature']}\">"
                             f"{sig['signature'][:12]}…</a> ({status})")
            await _send(bot, chat_id, "\n".join(lines))
        store.set_wallet_last_sig(chat_id, row["address"], newest)


async def poller(app) -> None:
    interval = app.bot_data["poll_interval"]
    while True:
        try:
            await poll_once(app)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("poll cycle failed")
        await asyncio.sleep(interval)


async def post_init(app: Application) -> None:
    app.bot_data["http"] = httpx.AsyncClient(
        timeout=app.bot_data["http_timeout"], follow_redirects=True,
        headers={"User-Agent": "solalert/0.1"},
    )
    app.bot_data["poller_task"] = asyncio.create_task(poller(app))


async def post_shutdown(app: Application) -> None:
    task = app.bot_data.get("poller_task")
    if task:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    client = app.bot_data.get("http")
    if client:
        await client.aclose()


def build_application() -> Application:
    Config.validate()
    logging.basicConfig(
        level=getattr(logging, Config.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    store = Store(Config.db_path)
    app = (
        Application.builder()
        .token(Config.telegram_token)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )
    app.bot_data.update(
        store=store,
        poll_interval=Config.poll_interval,
        default_cooldown=Config.cooldown,
        http_timeout=Config.http_timeout,
        solana_rpc=Config.solana_rpc,
        dexscreener_url=Config.dexscreener_url,
    )
    register(app)
    return app


def main() -> None:
    build_application().run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
