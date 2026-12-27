<div align="center">

<img src="chainconnect.png" alt="chainConnect.network Emblem" width="84" />

# chainConnect.network — bitconnectGateway Peer-To-Peer Verifier

**Watch-Only • Zero RPC • Volatile RAM • Dual-Chain P2P Verifier for BitConnect BCC & BitConnectX BCCX**

</div>

`mesh_verify.py` is a standalone Python `tkinter` desktop verifier for **BitConnect (`BCC`)** and **BitConnectX (`BCCX`)** peer-to-peer networks. When you click **Find Peers**, it performs explicit, user-triggered outbound TCP handshakes (`version` / `verack` / `getaddr`) to evaluate peer reachability, advertised block heights, connection/handshake latency, jitter, clock skew, and quorum health before outputting copyable `addnode=` lines.

It opens **zero listening ports**, makes **zero RPC calls**, never reads or writes `wallet.dat`, `peers.dat`, or `.conf` files, and keeps session memory strictly in volatile RAM.

## Table of Contents

- [Why This Tool Exists](#why-this-tool-exists)
- [Screenshots](#screenshots)
- [Technical Specifications](#technical-specifications)
- [How to Use It](#how-to-use-it)
- [Config File Mapping](#config-file-mapping)
- [Discovery Engine & Quorum Gates](#discovery-engine--quorum-gates)
- [Security, Privacy & Scope Boundaries](#security-privacy--scope-boundaries)
- [Building & Packaging](#building--packaging)
- [Troubleshooting](#troubleshooting)

## Why This Tool Exists

Legacy P2P networks often suffer from stale DNS seeds, asymmetric routing, and IP churn:

* **Protocol-scoped verification:** Performs targeted `version` / `verack` / `getaddr` checks against `BCC` and `BCCX` wire magic and checksums rather than blind port sweeps.
* **IPv4 / IPv6 asymmetry:** Dual-stack resolution (`AF_INET` and `AF_INET6`) catches peers reachable on one address family when the other is firewalled, NAT-blocked, or timing out.
* **Dynamic IP rotation:** Residential ISPs, VPS instances, and relays rotate addresses over time; live gossip traversal surfaces active endpoints instead of relying solely on static lists.
* **Multi-node & dual-chain disambiguation:** Endpoints are keyed by `(ip, port)` so co-hosted `BCC` and `BCCX` instances—or multiple nodes sharing one NAT/VPS IP—do not overwrite each other's metadata.

## Screenshots

| Full Window View | Live Quorum & Peer Dossier |
| :---: | :---: |
| ![Dashboard Full Screen](screenshots/dashboard-fullscreen.PNG) | ![Dashboard Live](screenshots/dashboard-live.PNG) |

## Technical Specifications

| Parameter / Component | Specification |
| :--- | :--- |
| **Target Chains** | BitConnect `BCC` (port `9239`, magic `325e6f86`, proto `60013`) and BitConnectX `BCCX` (port `33089`, magic `b8087209`, proto `60013`) |
| **Wire Messages** | `version` (advertised as `/chainConnect/`), `verack`, `getaddr`, and validated `addr` entries |
| **Default Seeds** | `chainconnect.network, 198.211.115.116, 159.65.9.178` |
| **Controls & Bounds** | `Hops`: `0–6` (default `2`) • `Peers`: `1–256` (default `32`) • `Workers`: `1–16` (default `6`) |
| **Quorum Thresholds** | `>= 2` confirmed endpoints, `>= 2` unique confirmed prefixes (`/24` IPv4, `/48` IPv6), height spread `<= 500`, clock skew `<= 7200s` |
| **Sampling & Timing** | Default timeout `3.2s` (adaptive `1.8s` on repeated prefix resets), `JITTER_SAMPLES = 3`, `addr` cap `64` per peer |
| **Session Memory** | `SessionMeshMemory` (thread-locked RAM): `ANCHOR_EXPIRY_RUNS = 5`, `MAX_HISTORY_RUNS = 5`, bounded IP/prefix caches |
| **UI & Theme** | `800×640` minimum resizable `tkinter`/`ttk` dark UI; `Segoe UI`/`Consolas` on Windows, `Ubuntu`/`IBM Plex Mono` on Linux/macOS |
| **Runtime Dependencies** | Python 3.10+ standard library (`tkinter`, `socket`, `threading`, `concurrent.futures`, `hashlib`, `ipaddress`, `struct`) |

## How to Use It

### Run from Source

Keep `mesh_verify.py`, `chainconnect.png`, and `chainconnect.ico` together in the project folder:

```powershell
python -W error -m py_compile .\mesh_verify.py
python -m unittest discover -s tests -v
python .\mesh_verify.py
```

### Interactive Workflow

1. **Enter seeds:** Leave the default seeds or supply comma/newline-separated hosts or IPs (without fixed ports to probe both chains).
2. **Tune bounds:** Set **Hops**, **Peers**, and **Workers**, then click **Find Peers** or press `Enter` (press `Esc` or click **Stop Search** to cancel).
3. **Inspect & copy:**
   * Click any `addnode=` line in the **Unified Peer List** to view its per-port dossier (status, chain affinity, `.conf` target, height, hop, connect/handshake/jitter timings, and session success rate).
   * Double-click a row to copy the raw `addnode=` line, or right-click to choose **raw** vs. **tagged** copy.
   * Use **Copy Best Peers** for verified/quorum lines (or live fallback responders when degraded) and **Copy All Peers** for all discovered raw `addnode=` entries.
4. **Track stability:** Review the 5-run health strip (green = Healthy Quorum, orange = Degraded Quorum, red = Isolated) and run history deltas (`New`, `Drop`, `dH`).

## Config File Mapping

Paste copied `addnode=` lines into the matching client configuration file (IPv6 addresses are bracketed by `format_addnode()`):

| OS | BitConnect BCC (`9239` / `325e6f86`) | BitConnectX BCCX (`33089` / `b8087209`) |
| :--- | :--- | :--- |
| **Windows** | `%APPDATA%\BitConnect\bitconnect.conf` | `%APPDATA%\BitConnectX\bitconnectx.conf` |
| **macOS** | `~/Library/Application Support/BitConnect/bitconnect.conf` | `~/Library/Application Support/BitConnectX/bitconnectx.conf` |
| **Linux** | `~/.bitconnect/bitconnect.conf` | `~/.bitconnectx/bitconnectx.conf` |

```ini
# bitconnect.conf (BitConnect BCC)
addnode=chainconnect.network

# bitconnectx.conf (BitConnectX BCCX)
addnode=chainconnect.network
```

## Discovery Engine & Quorum Gates

* **BFS hop buckets & diversity caps:** Queues endpoints by hop level with per-prefix (`MAXIMUM_PER_PREFIX_QUEUE = 3`) and per-cluster (`MAXIMUM_PER_CLUSTER_QUEUE = 6`, `/16` IPv4 or `/32` IPv6) limits, prioritizing unseen prefixes at hop `>= 2`.
* **Triage, confirmation & cross-chain checks:** Runs an initial handshake pass, re-samples up to `min(32, max(12, maximum_peers // 4))` peers across distinct prefixes for jitter/confirmation, and probes the opposite chain port on live hosts where missing.
* **Gossip hygiene:** Validates `addr` entry timestamps (`1420070400` to `min(4922848000, now + 86400)`), filters non-routable/private/loopback/reserved IPs, and normalizes non-target ports to the probed chain default.
* **Fallback retry:** If DNS resolution yields no initial candidates—or if **Healthy Quorum** is not met—unconfirmed `(ip, port)` entries from `EMERGENCY_FALLBACK_SEEDS` are retried automatically and surfaced with diagnostics in the inspector.

## Security, Privacy & Scope Boundaries

* **What it guarantees:** Watch-only outbound TCP probing on user request, zero RPC, zero wallet/config reads or writes, zero log/database/registry persistence by the app itself, and external GitHub links only on click.
* **Honest scope limits:**
  * **Outbound sockets are used:** Live P2P verification requires outbound TCP sockets; there are no listening ports or telemetry beacons.
  * **Not a `blk*.dat` forensic reader:** Flat-file block streaming, coinstake splits, Gini/UTXO analytics, and replay belong to separate offline tools.
  * **Handshake != consensus proof:** A `version`/`verack` response confirms advertised reachability and metadata, not full block validation. Back up `wallet.dat` and `.conf` files before restarting nodes.

## Building & Packaging

Automated cross-platform builds live in `.github/workflows/bitconnectGateway-Peer-To-Peer-Verifier.yml` (triggered on `v*` tags or `workflow_dispatch`):

* **Windows (`windows-latest`):** Generates `chainconnect.ico` via Pillow when possible, builds a `--onefile --windowed` `.exe`, and packages `bitconnectGateway-Peer-To-Peer-Verifier-Windows.zip`.
* **macOS (`macos-latest`):** Attempts `chainconnect.icns` generation, builds with PyInstaller, and archives `.app` or binary as `bitconnectGateway-Peer-To-Peer-Verifier-macOS.zip`.
* **Ubuntu/Linux (`ubuntu-latest`):** Installs `python3-tk`, builds the executable, and packages `bitconnectGateway-Peer-To-Peer-Verifier-Linux-Ubuntu.tar.gz`.
* **Release publishing:** On `refs/tags/v*`, `publish-release` downloads all artifacts, generates `SHA256SUMS.txt`, and attaches archives + checksums to the GitHub Release.

## Troubleshooting

* **Degraded / Isolated quorum:** Increase **Peers** or **Hops**, verify outbound access to `9239` and `33089`, and inspect DNS-vs-fallback notes in the status/inspector bars.
* **Missing icon warning:** If `chainconnect.png` is absent beside the script or bundle, the UI still launches with a fallback emblem.
* **Line endings in Git:** Keep a repository-root `.gitattributes` enforcing `eol=lf` for text/scripts/YAML and `binary` for images and archives so Windows checkouts do not trigger CRLF warnings on Unix runners.
