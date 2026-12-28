# mesh-press/

Static dual-chain telemetry dashboard generator for **chainConnect.network**.

## How It Works
* `render_mesh.py` — Reads public telemetry (`network-status/health.json`, `network-status/connections.json`, `p2p-seed/peers.json`, and `network-status/history.jsonl`) and outputs `dist/` (including `mesh.json`), assembled under `/mesh/` on GitHub Pages.
* Browser charts render inline without external CDN dependencies.

## Guardrails
* Strict chain separation between **BCC** (`9239`, `325e6f86`) and **BCCX** (`33089`, `b8087209`).
* Factual protocol telemetry only—no fabricated metrics or APY claims.
