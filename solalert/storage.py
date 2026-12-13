"""SQLite persistence: watchlists, alert thresholds, wallet trackers, settings."""
import os
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS watches (
    chat_id      INTEGER NOT NULL,
    mint         TEXT    NOT NULL,
    label        TEXT    NOT NULL DEFAULT '',
    price_above  REAL,
    pct_move     REAL,
    mcap_above   REAL,
    vol_above    REAL,
    last_price   REAL,
    last_mcap    REAL,
    last_vol     REAL,
    last_alert_at REAL,
    PRIMARY KEY (chat_id, mint)
);
CREATE TABLE IF NOT EXISTS wallets (
    chat_id  INTEGER NOT NULL,
    address  TEXT    NOT NULL,
    label    TEXT    NOT NULL DEFAULT '',
    last_sig TEXT,
    PRIMARY KEY (chat_id, address)
);
CREATE TABLE IF NOT EXISTS settings (
    chat_id  INTEGER PRIMARY KEY,
    cooldown INTEGER,
    muted    INTEGER NOT NULL DEFAULT 0
);
"""


class Store:
    """Thread-safe wrapper around a single SQLite connection."""

    def __init__(self, path: str):
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    def _execute(self, sql: str, params: tuple = ()):
        with self._lock:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql: str, params: tuple = ()):
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    # ---- watches -------------------------------------------------------
    def add_watch(self, chat_id: int, mint: str, label: str = "") -> bool:
        cur = self._execute(
            "INSERT OR IGNORE INTO watches (chat_id, mint, label) VALUES (?, ?, ?)",
            (chat_id, mint, label),
        )
        return cur.rowcount > 0

    def remove_watch(self, chat_id: int, mint: str) -> bool:
        cur = self._execute(
            "DELETE FROM watches WHERE chat_id = ? AND mint = ?", (chat_id, mint)
        )
        return cur.rowcount > 0

    def list_watches(self, chat_id: int):
        return self._query(
            "SELECT * FROM watches WHERE chat_id = ? ORDER BY mint", (chat_id,)
        )

    def all_watches(self):
        return self._query("SELECT * FROM watches")

    def set_alert(self, chat_id: int, mint: str, kind: str, value) -> bool:
        columns = {"price": "price_above", "pct": "pct_move",
                   "mcap": "mcap_above", "vol": "vol_above"}
        column = columns.get(kind)
        if column is None:
            return False
        cur = self._execute(
            f"UPDATE watches SET {column} = ? WHERE chat_id = ? AND mint = ?",
            (value, chat_id, mint),
        )
        return cur.rowcount > 0

    def clear_alert(self, chat_id: int, mint: str, kind: str) -> bool:
        columns = {"price": "price_above", "pct": "pct_move",
                   "mcap": "mcap_above", "vol": "vol_above"}
        column = columns.get(kind)
        if column is None:
            return False
        cur = self._execute(
            f"UPDATE watches SET {column} = NULL WHERE chat_id = ? AND mint = ?",
            (chat_id, mint),
        )
        return cur.rowcount > 0

    def update_market_state(self, chat_id: int, mint: str, price, mcap, volume):
        self._execute(
            "UPDATE watches SET last_price = ?, last_mcap = ?, last_vol = ? "
            "WHERE chat_id = ? AND mint = ?",
            (price, mcap, volume, chat_id, mint),
        )

    def mark_alert(self, chat_id: int, mint: str) -> None:
        self._execute(
            "UPDATE watches SET last_alert_at = ? WHERE chat_id = ? AND mint = ?",
            (time.time(), chat_id, mint),
        )

    # ---- wallets -------------------------------------------------------
    def add_wallet(self, chat_id: int, address: str, label: str = "") -> bool:
        cur = self._execute(
            "INSERT OR IGNORE INTO wallets (chat_id, address, label) VALUES (?, ?, ?)",
            (chat_id, address, label),
        )
        return cur.rowcount > 0

    def remove_wallet(self, chat_id: int, address: str) -> bool:
        cur = self._execute(
            "DELETE FROM wallets WHERE chat_id = ? AND address = ?",
            (chat_id, address),
        )
        return cur.rowcount > 0

    def list_wallets(self, chat_id: int):
        return self._query(
            "SELECT * FROM wallets WHERE chat_id = ? ORDER BY address", (chat_id,)
        )

    def all_wallets(self):
        return self._query("SELECT * FROM wallets")

    def set_wallet_last_sig(self, chat_id: int, address: str, sig: str) -> None:
        self._execute(
            "UPDATE wallets SET last_sig = ? WHERE chat_id = ? AND address = ?",
            (sig, chat_id, address),
        )

    # ---- settings ------------------------------------------------------
    def get_settings(self, chat_id: int, default_cooldown: int):
        rows = self._query("SELECT * FROM settings WHERE chat_id = ?", (chat_id,))
        if not rows:
            return {"cooldown": default_cooldown, "muted": 0}
        row = rows[0]
        return {
            "cooldown": row["cooldown"] if row["cooldown"] is not None else default_cooldown,
            "muted": row["muted"],
        }

    def set_cooldown(self, chat_id: int, seconds: int) -> None:
        self._execute(
            "INSERT INTO settings (chat_id, cooldown) VALUES (?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET cooldown = excluded.cooldown",
            (chat_id, seconds),
        )

    def set_muted(self, chat_id: int, muted: bool) -> None:
        self._execute(
            "INSERT INTO settings (chat_id, muted) VALUES (?, ?) "
            "ON CONFLICT(chat_id) DO UPDATE SET muted = excluded.muted",
            (chat_id, int(muted)),
        )

    def close(self) -> None:
        with self._lock:
            self._conn.close()
