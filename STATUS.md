# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-Online-brightgreen?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2430725-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-Relay%20Only-orange?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-656041-FF6B00?style=flat-square)

**Last Automated Sweep (UTC):** `2026-12-30T13:48:13Z` *(runs every 6 hours via GitHub Actions)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `ONLINE` | `RELAY_ONLY` |
| **Consensus Chain Tip / Best Tip** | `2,430,725` / `2,430,725` | `656,041` / `656,041` |
| **Blocks Advanced (vs. Prior Sweep)** | `+86` | `+1` |
| **Reachable / Probed Nodes** | `3 / 14` | `0 / 3` |
| **Verified Relay Probes** | `2` | `2` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `3` / `0` / `0` | `0` / `0` / `0` |
| **Protocol Versions** | `v60013` (3) | _None reported_ |
| **Observed Client User Agents** | `Satoshi:1.1.0` (2), `Satoshi:1.0.0` (1) | _None reported_ |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** No chain splits or stalled-tip alerts detected.
- **`BCCX`:** CRAWLER_EMPTY_RELAY_OK: 0 clearnet crawler peers responded, but 2 relay probe(s) verified.

---

## Live Relay & Seed Probe Printout

| Chain | Port | Best Height | Verified Endpoints | Latency (ms) |
| :--- | :--- | :--- | :--- | :--- |
| `BCC` | `9239` | `2,430,725` | `144.202.27.52:9239`, `chainconnect.network:9239` | `chainconnect.network:9239=139.7`, `144.202.27.52:9239=57.9` |
| `BCCX` | `33089` | `656,041` | `144.202.27.52:33089`, `chainconnect.network:33089` | `chainconnect.network:33089=140.3`, `144.202.27.52:33089=57.4` |

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-30T13:48:13Z` | `2,430,725` | `3` | `656,041` | `0` |
| `2026-12-30T05:23:18Z` | `2,430,639` | `2` | `656,040` | `1` |
| `2026-12-30T00:16:15Z` | `2,430,594` | `2` | `656,040` | `1` |
| `2026-12-30T00:09:06Z` | `2,430,593` | `1` | `656,040` | `0` |
| `2026-12-29T23:26:25Z` | `2,430,587` | `3` | `656,040` | `1` |
| `2026-12-29T23:24:15Z` | `2,430,587` | `2` | `656,040` | `1` |
| `2026-12-29T23:12:57Z` | `2,430,586` | `3` | `656,040` | `1` |
| `2026-12-29T23:08:48Z` | `2,430,585` | `2` | `656,040` | `1` |
| `2026-12-29T14:40:48Z` | `2,430,499` | `2` | `656,040` | `1` |
| `2026-12-29T01:33:35Z` | `2,430,365` | `2` | `656,034` | `1` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
- **Live Relay & Seed Probe Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json`
