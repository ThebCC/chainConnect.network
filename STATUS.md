# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-Degraded-yellow?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2429836-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-Online-brightgreen?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-655636-FF6B00?style=flat-square)

**Last Automated Sweep (UTC):** `2026-12-20T23:48:12Z` *(runs every 6 hours via GitHub Actions)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `DEGRADED` | `ONLINE` |
| **Consensus Chain Tip / Best Tip** | `2,429,836` / `2,429,836` | `655,636` / `655,636` |
| **Blocks Advanced (vs. Prior Sweep)** | `+0` | `+0` |
| **Reachable / Probed Nodes** | `1 / 9` | `4 / 8` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `0` / `1` / `0` | `0` / `4` / `0` |
| **Protocol Versions** | `v60013` (1) | `v60013` (4) |
| **Observed Client User Agents** | `Satoshi:1.1.0` (1) | `Satoshi:1.0.0` (4) |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** No chain splits or stalled-tip alerts detected.
- **`BCCX`:** No chain splits or stalled-tip alerts detected.

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-20T23:48:12Z` | `2,429,836` | `1` | `655,636` | `4` |
| `2026-12-18T15:33:14Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T11:55:22Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T03:45:42Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T21:45:13Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T12:16:41Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T04:29:25Z` | `0` | `0` | `0` | `0` |
| `2026-12-16T23:43:56Z` | `0` | `0` | `0` | `0` |
| `2026-12-16T16:39:14Z` | `0` | `0` | `0` | `0` |
| `2026-12-16T01:51:25Z` | `0` | `0` | `0` | `0` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
