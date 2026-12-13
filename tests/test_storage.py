import os
import tempfile

from solalert.storage import Store


def make_store():
    fd, path = tempfile.mkstemp(suffix=".sqlite3")
    os.close(fd)
    return Store(path), path


def test_watch_crud():
    store, path = make_store()
    try:
        assert store.add_watch(1, "So11111111111111111111111111111111111111112", "SOL")
        assert not store.add_watch(1, "So11111111111111111111111111111111111111112")
        rows = store.list_watches(1)
        assert len(rows) == 1 and rows[0]["label"] == "SOL"
        assert store.set_alert(1, rows[0]["mint"], "price", 100.0)
        assert store.list_watches(1)[0]["price_above"] == 100.0
        assert store.clear_alert(1, rows[0]["mint"], "price")
        assert store.remove_watch(1, rows[0]["mint"])
        assert store.list_watches(1) == []
    finally:
        store.close()
        os.unlink(path)


def test_wallet_and_settings():
    store, path = make_store()
    try:
        addr = "9xQeWvG816bUx9EPjHmaT23yvVM2ZWbrrpZb9PusVFin"
        assert store.add_wallet(2, addr)
        store.set_wallet_last_sig(2, addr, "sig1")
        assert store.list_wallets(2)[0]["last_sig"] == "sig1"
        store.set_cooldown(2, 42)
        store.set_muted(2, True)
        settings = store.get_settings(2, 300)
        assert settings == {"cooldown": 42, "muted": 1}
        assert store.get_settings(3, 300) == {"cooldown": 300, "muted": 0}
    finally:
        store.close()
        os.unlink(path)
