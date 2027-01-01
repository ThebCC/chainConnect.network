# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-Online-brightgreen?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2430960-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-Degraded-yellow?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-656067-FF6B00?style=flat-square)

**Last Automated Sweep (UTC):** `2027-01-01T14:39:27Z` *(runs every 6 hours via GitHub Actions)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `ONLINE` | `DEGRADED` |
| **Consensus Chain Tip / Best Tip** | `2,430,960` / `2,430,960` | `656,067` / `656,067` |
| **Blocks Advanced (vs. Prior Sweep)** | `+29` | `+3` |
| **Reachable / Probed Nodes** | `2 / 9` | `1 / 4` |
| **Verified Relay Probes** | `2` | `2` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `2` / `0` / `0` | `1` / `0` / `0` |
| **Protocol Versions** | `v60013` (2) | `v60013` (1) |
| **Observed Client User Agents** | `Satoshi:1.1.0` (2) | `Satoshi:1.1.0` (1) |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** No chain splits or stalled-tip alerts detected.
- **`BCCX`:** No chain splits or stalled-tip alerts detected.

---

## Live Relay & Seed Probe Printout

| Chain | Port | Best Height | Verified Endpoints | Latency (ms) |
| :--- | :--- | :--- | :--- | :--- |
| `BCC` | `9239` | `2,430,960` | `144.202.27.52:9239`, `chainconnect.network:9239` | `chainconnect.network:9239=76.4`, `144.202.27.52:9239=15.2` |
| `BCCX` | `33089` | `656,067` | `144.202.27.52:33089`, `chainconnect.network:33089` | `chainconnect.network:33089=81.2`, `144.202.27.52:33089=21.9` |

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2027-01-01T14:39:27Z` | `2,430,960` | `2` | `656,067` | `1` |
| `2027-01-01T05:46:22Z` | `2,430,931` | `3` | `656,064` | `1` |
| `2026-12-31T23:14:54Z` | `2,430,915` | `2` | `656,059` | `0` |
| `2026-12-31T13:59:56Z` | `2,430,879` | `2` | `656,053` | `0` |
| `2026-12-31T05:25:20Z` | `2,430,844` | `1` | `656,051` | `1` |
| `2026-12-30T23:22:08Z` | `2,430,801` | `3` | `656,047` | `0` |
| `2026-12-30T13:48:13Z` | `2,430,725` | `3` | `656,041` | `0` |
| `2026-12-30T05:23:18Z` | `2,430,639` | `2` | `656,040` | `1` |
| `2026-12-30T00:16:15Z` | `2,430,594` | `2` | `656,040` | `1` |
| `2026-12-30T00:09:06Z` | `2,430,593` | `1` | `656,040` | `0` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
- **Live Relay & Seed Probe Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json`
