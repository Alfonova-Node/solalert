"""Telegram command handlers."""
import html
import logging
import re

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

from .alerts import fmt_price, fmt_usd
from .providers import DexScreener

log = logging.getLogger(__name__)

BASE58 = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")
MINTS = re.compile(r"[1-9A-HJ-NP-Za-km-z]{32,44}")

HELP = (
    "<b>SolAlert commands</b>\n"
    "/watch &lt;mint&gt; [label] - track a token\n"
    "/unwatch &lt;mint&gt; - stop tracking\n"
    "/list - your watchlist and thresholds\n"
    "/price &lt;mint&gt; - quote right now\n"
    "/setalert &lt;mint&gt; price|pct|mcap|vol &lt;value&gt;\n"
    "/delalert &lt;mint&gt; price|pct|mcap|vol\n"
    "/wallet &lt;address&gt; [label] - track a public wallet\n"
    "/unwallet &lt;address&gt; - stop tracking\n"
    "/wallets - your tracked wallets\n"
    "/cooldown &lt;seconds&gt; - per-watch alert cooldown\n"
    "/mute on|off - pause alerts for this chat\n"
    "/status - current settings"
)


def _store(context):
    return context.application.bot_data["store"]


def _deps(context):
    return context.application.bot_data


def _valid_mint(value: str) -> bool:
    return bool(BASE58.match(value))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(
        "Solana token &amp; wallet alerts in Telegram.\n\n" + HELP,
        parse_mode=ParseMode.HTML,
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_message.reply_text(HELP, parse_mode=ParseMode.HTML)


async def watch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    args = context.args or []
    if not args or not _valid_mint(args[0]):
        await update.effective_message.reply_text(
            "Usage: /watch &lt;mint&gt; [label]  (base58 token address)",
            parse_mode=ParseMode.HTML,
        )
        return
    mint = args[0]
    label = " ".join(args[1:])[:40]
    added = _store(context).add_watch(chat_id, mint, label)
    text = f"Watching <code>{html.escape(mint)}</code>" if added else "Already watching that token."
    await update.effective_message.reply_text(text, parse_mode=ParseMode.HTML)


async def unwatch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if not args:
        await update.effective_message.reply_text("Usage: /unwatch <mint>")
        return
    removed = _store(context).remove_watch(update.effective_chat.id, args[0])
    await update.effective_message.reply_text("Removed." if removed else "Not in your watchlist.")


async def list_watches(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    rows = _store(context).list_watches(update.effective_chat.id)
    if not rows:
        await update.effective_message.reply_text("Watchlist is empty. Add one with /watch <mint>.")
        return
    lines = ["<b>Watchlist</b>"]
    for row in rows:
        parts = [f"• <code>{html.escape(row['mint'])}</code>"]
        if row["label"]:
            parts.append(f"({html.escape(row['label'])})")
        thresholds = []
        if row["price_above"] is not None:
            thresholds.append(f"price≥{fmt_price(row['price_above'])}")
        if row["pct_move"] is not None:
            thresholds.append(f"±{row['pct_move']:.1f}%")
        if row["mcap_above"] is not None:
            thresholds.append(f"mcap≥{fmt_usd(row['mcap_above'])}")
        if row["vol_above"] is not None:
            thresholds.append(f"vol≥{fmt_usd(row['vol_above'])}")
        if thresholds:
            parts.append("[" + ", ".join(thresholds) + "]")
        lines.append(" ".join(parts))
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def set_alert(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if len(args) != 3 or args[1] not in {"price", "pct", "mcap", "vol"}:
        await update.effective_message.reply_text(
            "Usage: /setalert <mint> price|pct|mcap|vol <value>"
        )
        return
    mint, kind, raw = args
    try:
        value = float(raw)
    except ValueError:
        await update.effective_message.reply_text("Value must be a number.")
        return
    if value <= 0:
        await update.effective_message.reply_text("Value must be positive.")
        return
    ok = _store(context).set_alert(update.effective_chat.id, mint, kind, value)
    if ok:
        await update.effective_message.reply_text(f"Alert set: {kind} {value:g} for {mint[:8]}…")
    else:
        await update.effective_message.reply_text("Token not watched. Use /watch first.")


async def del_alert(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if len(args) != 2 or args[1] not in {"price", "pct", "mcap", "vol"}:
        await update.effective_message.reply_text("Usage: /delalert <mint> price|pct|mcap|vol")
        return
    ok = _store(context).clear_alert(update.effective_chat.id, args[0], args[1])
    await update.effective_message.reply_text("Cleared." if ok else "Nothing to clear.")


async def price(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if not args or not _valid_mint(args[0]):
        await update.effective_message.reply_text("Usage: /price <mint>")
        return
    deps = _deps(context)
    stats = await DexScreener(deps["http"], deps["dexscreener_url"]).get_tokens([args[0]])
    token = stats.get(args[0])
    if token is None:
        await update.effective_message.reply_text("No market found for that mint.")
        return
    await update.effective_message.reply_text(
        f"<b>{html.escape(token.symbol)}</b>\n"
        f"Price: {fmt_price(token.price)}\n"
        f"Market cap: {fmt_usd(token.market_cap)}\n"
        f"24h volume: {fmt_usd(token.volume_24h)}\n"
        f"Liquidity: {fmt_usd(token.liquidity)}\n"
        f"<code>{html.escape(token.mint)}</code>",
        parse_mode=ParseMode.HTML,
    )


async def wallet(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if not args or not _valid_mint(args[0]):
        await update.effective_message.reply_text("Usage: /wallet <address> [label]")
        return
    label = " ".join(args[1:])[:40]
    added = _store(context).add_wallet(update.effective_chat.id, args[0], label)
    await update.effective_message.reply_text(
        "Wallet tracked." if added else "Already tracking that wallet."
    )


async def unwallet(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if not args:
        await update.effective_message.reply_text("Usage: /unwallet <address>")
        return
    removed = _store(context).remove_wallet(update.effective_chat.id, args[0])
    await update.effective_message.reply_text("Removed." if removed else "Wallet not tracked.")


async def wallets(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    rows = _store(context).list_wallets(update.effective_chat.id)
    if not rows:
        await update.effective_message.reply_text("No wallets tracked.")
        return
    lines = ["<b>Wallets</b>"]
    for row in rows:
        suffix = f" ({html.escape(row['label'])})" if row["label"] else ""
        lines.append(f"• <code>{html.escape(row['address'])}</code>{suffix}")
    await update.effective_message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)


async def cooldown(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    try:
        seconds = int(args[0])
    except (IndexError, ValueError):
        await update.effective_message.reply_text("Usage: /cooldown <seconds>")
        return
    if seconds < 0:
        await update.effective_message.reply_text("Must be zero or positive.")
        return
    _store(context).set_cooldown(update.effective_chat.id, seconds)
    await update.effective_message.reply_text(f"Cooldown set to {seconds}s.")


async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    args = context.args or []
    if not args or args[0].lower() not in {"on", "off"}:
        await update.effective_message.reply_text("Usage: /mute on|off")
        return
    _store(context).set_muted(update.effective_chat.id, args[0].lower() == "on")
    await update.effective_message.reply_text(f"Alerts muted: {args[0].lower()}.")


async def status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    deps = _deps(context)
    settings = _store(context).get_settings(update.effective_chat.id, deps["default_cooldown"])
    watches = len(_store(context).list_watches(update.effective_chat.id))
    wallet_rows = len(_store(context).list_wallets(update.effective_chat.id))
    await update.effective_message.reply_text(
        f"Poll interval: {deps['poll_interval']}s\n"
        f"Alert cooldown: {settings['cooldown']}s\n"
        f"Muted: {'yes' if settings['muted'] else 'no'}\n"
        f"Tokens watched: {watches}\n"
        f"Wallets tracked: {wallet_rows}"
    )


def register(app) -> None:
    from telegram.ext import CommandHandler

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("watch", watch))
    app.add_handler(CommandHandler("unwatch", unwatch))
    app.add_handler(CommandHandler("list", list_watches))
    app.add_handler(CommandHandler("price", price))
    app.add_handler(CommandHandler("setalert", set_alert))
    app.add_handler(CommandHandler("delalert", del_alert))
    app.add_handler(CommandHandler("wallet", wallet))
    app.add_handler(CommandHandler("unwallet", unwallet))
    app.add_handler(CommandHandler("wallets", wallets))
    app.add_handler(CommandHandler("cooldown", cooldown))
    app.add_handler(CommandHandler("mute", mute))
    app.add_handler(CommandHandler("status", status))
