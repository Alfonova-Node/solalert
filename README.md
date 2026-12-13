# SolAlert - Solana token & wallet alerts for Telegram

A lightweight Python Telegram bot that watches Solana tokens and public
wallets and pushes customizable alerts: price thresholds, percent moves,
market-cap milestones, 24h volume levels and wallet transactions.

Built for the SATWORK bounty **SW-1003 (Develop a Telegram Token Alert Bot)**.

## Features

- **Token watchlists by contract address** - `/watch <mint> [label]`
- **Price alerts** - absolute threshold crossing *and* percent move per poll
- **Market-cap milestone alerts** - notify when mcap crosses a level
- **24h volume alerts** - notify when volume crosses a level
- **Public wallet notifications** - new signatures for tracked addresses,
  with Solscan links and failed-tx status
- **Per-chat configuration** - cooldown, mute
- **Reliable error handling** - per-request retries with backoff; one failing
  chat or provider never stops the poll loop
- **Lightweight** - one process, SQLite storage, long polling (no webhook,
  no external queue, no database server)

## Bounty criteria coverage

See [`docs/CRITERIA.md`](docs/CRITERIA.md) for a requirement-by-requirement map to the
code and tests.

## Commands

```
/watch <mint> [label]          track a token
/unwatch <mint>               stop tracking
/list                         watchlist + thresholds
/price <mint>                 quote now
/setalert <mint> price|pct|mcap|vol <value>
/delalert <mint> price|pct|mcap|vol
/wallet <address> [label]     track a public wallet
/unwallet <address>
/wallets
/cooldown <seconds>           per-watch alert cooldown
/mute on|off
/status
```

## Data sources

| Data | Source | Key required |
| --- | --- | --- |
| Price, market cap, 24h volume, liquidity | DexScreener public API | no |
| Wallet signatures | Solana JSON-RPC | no (public RPC is rate limited) |

For production wallet tracking use your own RPC endpoint (Helius, QuickNode,
Triton, ...) via `SOLANA_RPC_URL`.

## Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # fill TELEGRAM_BOT_TOKEN
set -a; . ./.env; set +a
.venv/bin/python run.py
```

Create a bot and get its token from [@BotFather](https://t.me/BotFather).

## Tests

```bash
.venv/bin/pip install pytest
.venv/bin/python -m pytest -q
```

The suite covers storage CRUD, alert-crossing logic, formatting, and the
DexScreener / Solana RPC parsers against mocked HTTP transports.

## Deployment

### systemd (recommended for a small VPS)

```bash
sudo mkdir -p /opt/solalert
sudo rsync -a ./ /opt/solalert/
cd /opt/solalert && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
sudo cp deploy/solalert.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now solalert
```

### Docker

```bash
docker build -t solalert .
docker run -d --env-file .env -v solalert-data:/data --name solalert solalert
```

## Architecture

```
run.py                  entrypoint
solalert/
  config.py             env configuration
  storage.py            SQLite: watches, wallets, settings (thread-safe)
  providers.py          DexScreener + Solana RPC clients with retry/backoff
  alerts.py             pure threshold/crossing logic and formatting
  handlers.py           Telegram commands
  main.py               Application wiring + background poll loop
tests/                  pytest suite
```

The poll loop runs every `POLL_INTERVAL` seconds inside the same asyncio
event loop as the Telegram handlers. Market data for all watched mints is
fetched in batches (30 mints per DexScreener request). Each watch stores its
last observed price/mcap/volume so alerts fire on *crossings*, not on every
poll, and a per-watch cooldown prevents alert spam.

## Notes and limitations

- The public Solana RPC endpoint is heavily rate limited; wallet tracking is
  best-effort there. A dedicated RPC is recommended.
- Alerts are evaluated once per poll interval, not on every tick.
- DexScreener aggregates across pairs; the deepest-liquidity pair is used
  for each token.
- The SQLite file is the only state; back it up if you care about watchlists.

## License

MIT
