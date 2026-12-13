# SW-1003 criteria coverage

Mapping between the bounty requirements and the implementation.

| Requirement | Where it lives | How it works |
| --- | --- | --- |
| Custom token watchlists via contract addresses | `solalert/handlers.py` (`/watch`, `/unwatch`, `/list`), `solalert/storage.py` (`watches` table) | Each chat stores its own mints with an optional label and per-mint thresholds. |
| Price movement alerts | `solalert/handlers.py` (`/setalert <mint> price|pct`), `solalert/main.py` poll loop, `solalert/alerts.py` (`crossed_above`, `pct_triggered`) | Absolute thresholds fire on upward crossings; percent alerts fire on the absolute move since the previous poll. |
| Market-cap milestone alerts | `solalert/storage.py` (`mcap_above`), `solalert/main.py`, `solalert/alerts.py` (`crossed_above`) | Fires once when market cap crosses the configured level; the level stays armed for the next crossing. |
| Trading-volume alerts | `solalert/storage.py` (`vol_above`), `solalert/main.py` | Same crossing logic applied to 24h volume from DexScreener. |
| Public wallet transaction notifications | `solalert/handlers.py` (`/wallet`, `/unwallet`, `/wallets`), `solalert/providers.py` (`SolanaRPC`), `solalert/main.py` | Polls `getSignaturesForAddress`, stores the last seen signature per wallet, and pushes new ones with Solscan links. |
| Simple Telegram commands | `solalert/handlers.py` | `/watch`, `/unwatch`, `/list`, `/price`, `/setalert`, `/delalert`, `/wallet`, `/unwallet`, `/wallets`, `/cooldown`, `/mute`, `/status`. |
| Reliable error handling | `solalert/providers.py`, `solalert/main.py` | HTTP retries with exponential backoff; per-chat and per-provider failures are caught so one bad request cannot stop the poll loop. |
| Lightweight deployment | `Dockerfile`, `docker-compose.yml`, `deploy/solalert.service`, `run.py` | One process, long polling, SQLite file storage - no webhook, queue or database server. |
| GitHub repository | https://github.com/Alfonova-Node/solalert | Public source. |
| Environment configuration example | `.env.example` | Every supported variable with defaults and comments. |
| Setup and deployment documentation | `README.md` | Quick start, systemd, Docker, architecture and limitations. |

## Test coverage

`tests/test_alerts.py` covers threshold crossing, percent moves and formatting.
`tests/test_storage.py` covers watch/wallet CRUD and alert thresholds.
`tests/test_providers.py` covers the DexScreener and Solana RPC parsers with mocked
HTTP transports.

Run everything with:

```bash
.venv/bin/python -m pytest -q
```
