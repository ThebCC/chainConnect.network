# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-1%20Reachable-brightgreen?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2430130-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-3%20Reachable-brightgreen?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-656015-FF6B00?style=flat-square)

**Last Sweep (UTC):** `2026-12-27T17:59:46Z` *(generated on **Desktop**; GitHub-hosted `ubuntu-latest` CI is guarded as a no-op on `0/0` because runners lack IPv6 and `86.152.244.209` ports `9239`/`33089` time out on IPv4)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `REACHABLE (DESKTOP)` | `REACHABLE (DESKTOP)` |
| **Consensus Chain Tip / Best Tip** | `2430130` / `2430130` | `656015` / `656015` |
| **Blocks Advanced (vs. Prior Sweep)** | `+0` | `+0` |
| **Reachable / Probed Nodes** | `1 / 7` | `3 / 8` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `1` / `0` / `0` | `1` / `2` / `0` |
| **Protocol Versions** | `60013` (1) | `60013` (3) |
| **Observed Client User Agents** | `Satoshi:1.1.0` (1) | `Satoshi:1.0.0` (3) |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** Desktop sweep verified 1/7 reachable peers at tip `2430130`.
- **`BCCX`:** Desktop sweep verified 3/8 reachable peers at tip `656015`.

### Transport Stage Summary (Aggregate, Zero Residential IP Retention)

- **BCC:** `dns_ok=2, ipv4_open=1, ipv4_refused=1, handshake_ok=1`
- **BCCX:** `dns_ok=2, ipv4_open=1, ipv4_timeout=1, handshake_ok=1`

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-27T17:59:46Z` | `2430130` | `1` | `656015` | `3` |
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
