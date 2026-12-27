# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-Online-brightgreen?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2430108-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-0%20Reachable-lightgrey?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-0-FF6B00?style=flat-square)

**Last Automated Sweep (UTC):** `2026-12-27T12:35:31Z` *(runs every 6 hours via GitHub Actions)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `ONLINE` | `UNREACHABLE` |
| **Consensus Chain Tip / Best Tip** | `2,430,108` / `2,430,108` | `0` / `0` |
| **Blocks Advanced (vs. Prior Sweep)** | `+272` | `+0` |
| **Reachable / Probed Nodes** | `3 / 16` | `0 / 3` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `3` / `0` / `0` | `0` / `0` / `0` |
| **Protocol Versions** | `v60013` (3) | _None reported_ |
| **Observed Client User Agents** | `Satoshi:1.1.0` (2), `Satoshi:1.0.0` (1) | _None reported_ |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** No chain splits or stalled-tip alerts detected.
- **`BCCX`:** NO_REACHABLE_PEERS: 0 clearnet peers responded during this sweep.

---

## Live Relay & Seed Probe Printout

| Chain | Port | Best Height | Verified Endpoints | Latency (ms) |
| :--- | :--- | :--- | :--- | :--- |
| `BCC` | `9239` | `2,430,128` | `144.202.27.52:9239`, `chainconnect.network:9239` | `chainconnect.network:9239=126.0`, `144.202.27.52:9239=36.6` |
| `BCCX` | `33089` | `656,015` | `144.202.27.52:33089`, `chainconnect.network:33089` | `chainconnect.network:33089=125.7`, `144.202.27.52:33089=36.1` |

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T12:35:31Z` | `2,430,108` | `3` | `0` | `0` |
| `2026-12-20T23:48:12Z` | `2,429,836` | `1` | `655,636` | `4` |
| `2026-12-18T15:33:14Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T11:55:22Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T03:45:42Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T21:45:13Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T12:16:41Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T04:29:25Z` | `0` | `0` | `0` | `0` |
| `2026-12-16T23:43:56Z` | `0` | `0` | `0` | `0` |
| `2026-12-16T16:39:14Z` | `0` | `0` | `0` | `0` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
- **Live Relay & Seed Probe Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json`
