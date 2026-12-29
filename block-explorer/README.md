# block-explorer/

Watch-only, static P2P header explorer for **BitConnect (BCC)** and **BitConnectX (BCCX)**.

## How It Works
* `fetch_headers.py` — Speaks the P2P wire protocol using chain-isolated magic bytes (`BCC`: `325e6f86` on port `9239`; `BCCX`: `b8087209` on port `33089`) to maintain a rolling header index under `data/` without scanning local `blk0001.dat` or wallet files.
* `render_explorer.py` — Builds static HTML/JSON chunks under `dist/`, which `chainconnect-hub.yml` publishes to `/explorer/`.

## Behaviour
* Block hashes are Scrypt, as these chains use. Every saved header must link to the one before it, or it is not published.
* A saved index that fails that check is thrown away and rebuilt.
* The first run walks from the start of the chain. It stops after `--max-seconds` per chain and carries on next run.

## Guardrails
* Zero wallet access, zero RPC exposure, and zero residential/RFC1918 IP retention.
* Rolling windows only—avoid committing deep historical block/transaction archives to Git.
