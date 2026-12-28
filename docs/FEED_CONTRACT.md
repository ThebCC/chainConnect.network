# chainConnect.network Feed Contract (`schema_version: 1`)

Read-only static telemetry contract for `chainconnect-hub.yml`, `mesh-press`, `block-explorer`, `BlockPress`, and `HASHLINE`.

## Canonical Endpoints (`/feeds/`)
* `peers.json` — Aggregate opt-in peer telemetry (`chains.BCC`, `chains.BCCX`). Zero residential or RFC1918 IPs.
* `health.json` — Dual-chain reachability, latency, tip heights, and rolling alert states.
* `connections.json` — Transport/stage counters and runner capability flags (`has_ipv6`, `ipv4_egress`).
* `mesh.json` — Defensive resolver payload consumed by `/` and `/mesh/`.
* `history.jsonl` — Append-only sweep log deduplicated by `ts_utc`.
* `peers-bcc.dat` (port `9239`, magic `325e6f86`) & `peers-bccx.dat` (port `33089`, magic `b8087209`).
* `SHA256SUMS.txt` & `checksums.json` — Includes `sha256`, `size_bytes`, `mtime_utc`, and `age_hours`.

## Guard-Skip & Claim Scopes
* When a GitHub-hosted sweep yields `0/0` reachable peers, publish an explicit guard-skip notice rather than fabricating tips or APY metrics.
* **Offline flat-file / GUI inspection:** `"rb"`-only, zero RPC, zero wallet/config writes, RAM-only runtime where stated.
* **Hub & crawler automation:** Outbound watch-only TCP telemetry only; no cloud full-node daemon.
