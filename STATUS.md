# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-Degraded-yellow?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2430171-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-Degraded-yellow?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-656022-FF6B00?style=flat-square)

**Last Automated Sweep (UTC):** `2026-12-28T01:48:27Z` *(runs every 6 hours via GitHub Actions)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `DEGRADED` | `DEGRADED` |
| **Consensus Chain Tip / Best Tip** | `2,430,171` / `2,430,171` | `656,022` / `656,022` |
| **Blocks Advanced (vs. Prior Sweep)** | `+6` | `+0` |
| **Reachable / Probed Nodes** | `3 / 15` | `1 / 4` |
| **Verified Relay Probes** | `2` | `2` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `3` / `0` / `0` | `1` / `0` / `0` |
| **Protocol Versions** | `v60013` (3) | `v60013` (1) |
| **Observed Client User Agents** | `Satoshi:1.1.0` (2), `Satoshi:1.0.0` (1) | `Satoshi:1.0.0` (1) |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** CHAIN_SPLIT_WARNING: 33% of reachable nodes report a non-consensus block height.
- **`BCCX`:** STALLED_TIP_NOTICE: Consensus block height remained at 656,022 since previous sweep.

---

## Live Relay & Seed Probe Printout

| Chain | Port | Best Height | Verified Endpoints | Latency (ms) |
| :--- | :--- | :--- | :--- | :--- |
| `BCC` | `9239` | `2,430,171` | `144.202.27.52:9239`, `chainconnect.network:9239` | `chainconnect.network:9239=84.2`, `144.202.27.52:9239=15.9` |
| `BCCX` | `33089` | `656,022` | `144.202.27.52:33089`, `chainconnect.network:33089` | `chainconnect.network:33089=84.2`, `144.202.27.52:33089=15.1` |

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-28T01:48:27Z` | `2,430,171` | `3` | `656,022` | `1` |
| `2026-12-28T01:25:44Z` | `2,430,165` | `2` | `656,022` | `0` |
| `2026-12-28T01:19:18Z` | `2,430,165` | `3` | `656,022` | `1` |
| `2026-12-28T00:50:36Z` | `2,430,164` | `2` | `0` | `0` |
| `2026-12-27T21:57:13Z` | `2,430,151` | `3` | `656,019` | `1` |
| `2026-12-27T18:52:40Z` | `2,430,133` | `2` | `656,015` | `1` |
| `2026-12-27T18:27:44Z` | `2,430,131` | `2` | `656,015` | `1` |
| `2026-12-27T17:59:46Z` | `2,430,130` | `1` | `656,015` | `3` |
| `2026-12-27T12:35:31Z` | `2,430,108` | `3` | `0` | `0` |
| `2026-12-20T23:48:12Z` | `2,429,836` | `1` | `655,636` | `4` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
- **Live Relay & Seed Probe Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json`
