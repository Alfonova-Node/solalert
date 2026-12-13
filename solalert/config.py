"""Environment-driven configuration."""
import os


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


class Config:
    telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    db_path = os.environ.get("SQLITE_PATH", "data/solalert.sqlite3")
    poll_interval = _int("POLL_INTERVAL", 120)
    cooldown = _int("ALERT_COOLDOWN", 300)
    http_timeout = _int("HTTP_TIMEOUT", 20)
    solana_rpc = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
    dexscreener_url = os.environ.get(
        "DEXSCREENER_URL", "https://api.dexscreener.com/latest/dex/tokens"
    )
    log_level = os.environ.get("LOG_LEVEL", "INFO")

    @classmethod
    def validate(cls) -> None:
        if not cls.telegram_token:
            raise SystemExit("TELEGRAM_BOT_TOKEN is required (see .env.example)")
