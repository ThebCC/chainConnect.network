# chainConnect.network (Underpin Kit)

Daemonless, zero-cost, IPv4-first TCP relay and reverse-tunnel kit for **BitConnect (BCC)** and **BitConnectX (BCCX)**.

Designed for `chainConnect.network/chainConnect.network/` so anyone can reproduce a lightweight relay without running blockchain daemons in paid cloud tiers.

## Core Requirements Coverage (0-10)
- **0 (Dumb TCP Relay / Local Seed):** Cloud VPS forwards TCP only; your local laptop runs the seed/upload node and reverse tunnel (`127.0.0.1` RPC stays private).
- **1 (`addnode=chainconnect.network`):** Works in `.conf` files for BCC (`9239`) and BCCX (`33089`).
- **2 & 3 (Light & Full Source Boots):** Documented and testable with isolated `-datadir` configs, `p2p-seed/peers.json`, and `getpeerinfo` verification.
- **4 (Bidirectional Traffic):** Verified on both ports across separate networks and cellular/NAT64 paths.
- **5 (Apps & Nodes):** Peerfinder, light clients, and full nodes connect through the relay.
- **6 & 7 (BCC / BCCX + Upstream Compatibility):** Strictly scoped to `github.com/bitconnectCoin/bitconnectCoin` and `github.com/bitconnectCoin/bitconnectX`.
- **8 (Reproducible Chain Isolation):** Separate ports (`9239` vs `33089`), magic-byte checks, zero cross-chain state, no fabricated APY/yield claims.
- **9 (Graceful Degradation):** Static/versioned fallback seed lists (`seeds/` + `p2p-seed/peers.json`) + TCP health probe (`sdk/probe_peers.py`).
- **10 (Telemetry & Abuse Guardrails):** `firewalld` rate limits + `nftables` concurrency/rate caps (`relay-vm/`).

## Related Repo Modules
- `network-status/render_status.py` — Generates static health/consensus feeds (`health.json` & `STATUS.md`) from `p2p-seed/peers.json`.
- `peer-helper/peer_helper.py` — Offline-first capsule workbench, SPV/wire dissector, and `--once` dual-stack probe.
