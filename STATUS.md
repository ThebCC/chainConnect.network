# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-2%20Reachable-brightgreen?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-2429324-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-2%20Reachable-brightgreen?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-655619-FF6B00?style=flat-square)

**Last Sweep (UTC):** `2026-12-19T02:17:05Z` *(generated on **Desktop**; GitHub-hosted `ubuntu-latest` CI is guarded as a no-op on `0/0` because runners lack IPv6 and `86.152.244.209` ports `9239`/`33089` time out on IPv4)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `REACHABLE (DESKTOP)` | `REACHABLE (DESKTOP)` |
| **Consensus Chain Tip / Best Tip** | `2429324` / `2429324` | `655619` / `655619` |
| **Blocks Advanced (vs. Prior Sweep)** | `+8` | `+0` |
| **Reachable / Probed Nodes** | `2 / 17` | `2 / 8` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `1` / `1` / `0` | `0` / `2` / `0` |
| **Protocol Versions** | `60013` (2) | `60013` (2) |
| **Observed Client User Agents** | `Satoshi:1.1.0` (1), `Satoshi:1.0.0` (1) | `Satoshi:1.0.0` (2) |
| **Public Opt-In Seed Nodes** | `0` | `0` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

- **`BCC`:** Desktop sweep verified 2/17 reachable peers at tip `2429324`.
- **`BCCX`:** Desktop sweep verified 2/8 reachable peers at tip `655619`.

### Transport Stage Summary (Aggregate, Zero Residential IP Retention)

- **BCC:** `dns_ok=5, ipv4_timeout=4, ipv4_refused=1, ipv6_open=1, handshake_ok=1`
- **BCCX:** `dns_ok=5, ipv4_timeout=4, ipv4_refused=1, ipv6_open=1, handshake_ok=1`

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
| `2026-12-19T02:17:05Z` | `2429324` | `2` | `655619` | `2` |
| `2026-12-19T01:43:46Z` | `2429316` | `1` | `655619` | `3` |
| `2026-12-19T00:11:51Z` | `2429288` | `4` | `655618` | `2` |
| `2026-12-18T17:04:25Z` | `2429202` | `2` | `655613` | `3` |
| `2026-12-18T17:03:31Z` | `2429202` | `1` | `655613` | `3` |
| `2026-12-18T15:33:14Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T11:55:22Z` | `0` | `0` | `0` | `0` |
| `2026-12-18T03:45:42Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T21:45:13Z` | `0` | `0` | `0` | `0` |
| `2026-12-17T12:16:41Z` | `0` | `0` | `0` | `0` |

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
