<div align="center">

<img src="chainconnect.png" alt="chainConnect.network Emblem" width="84" />

# chainConnect.network - bitconnectGateway Peer-To-Peer Verifier

**Watch-Only • Zero RPC • Volatile RAM • Dual-Chain Peer Checker for BitConnect BCC & BitConnectX BCCX**

</div>

Standalone `tkinter` desktop verifier (`mesh_verify.py`) that scans the public internet purely for peers speaking the **BitConnect BCC** and **BitConnectX BCCX** protocols. When you click **Find Peers**, it runs explicit, user-triggered outbound P2P handshakes (`version` / `verack` / `getaddr`) to check live peers, advertised heights, latency/jitter, and clock skew.

It opens zero listening ports, makes zero RPC calls, never reads or writes `wallet.dat` or `.conf` files, and keeps all session state in volatile RAM.

## Screenshots

| Full Window View | Live Quorum & Peer Dossier |
| :---: | :---: |
| ![Dashboard Full Screen](screenshots/dashboard-fullscreen.PNG) | ![Dashboard Live](screenshots/dashboard-live.PNG) |

## Config File Mapping

`mesh_verify.py` copies `addnode=` lines to your clipboard so you can paste them into the matching client configuration file yourself:

| OS | BitConnect BCC (Port `9239`, Magic `325e6f86`) | BitConnectX BCCX (Port `33089`, Magic `b8087209`) |
| :--- | :--- | :--- |
| **Windows** | `%APPDATA%\BitConnect\bitconnect.conf` | `%APPDATA%\BitConnectX\bitconnectx.conf` |
| **macOS** | `~/Library/Application Support/BitConnect/bitconnect.conf` | `~/Library/Application Support/BitConnectX/bitconnectx.conf` |
| **Linux** | `~/.bitconnect/bitconnect.conf` | `~/.bitconnectx/bitconnectx.conf` |

Example lines (IPv6 entries are bracketed to match `format_addnode()`):

```ini
# bitconnect.conf (BitConnect BCC)
addnode=chainconnect.network

# bitconnectx.conf (BitConnectX BCCX)
addnode=chainconnect.network
```

## Why Multi-Port & Dynamic IP Probing Matters

* **Protocol-only scanning:** This tool does not perform general port scanning—it checks purely for nodes that respond with the **BitConnect BCC** (`325e6f86`, port `9239`) or **BitConnectX BCCX** (`b8087209`, port `33089`) wire protocol and checksums. Everything else is ignored.
* **IPv4 vs. IPv6 asymmetry:** Seed hosts and relays do not always have matching reachability on both address families. An IPv4 route can time out or sit behind NAT while IPv6 answers (or vice versa), so probing both `9239` and `33089` across resolved addresses avoids missing live nodes.
* **Dynamic IP rotation:** Residential ISPs, cloud instances, and ephemeral relays frequently rotate external IP addresses, and `addr` gossip can lag behind churn. Re-running discovery catches fresh peers instead of relying on stale `addnode=` entries.
* **Multiple nodes behind one IP:** Shared VPS hosts, CGNAT gateways, and home networks often run more than one node—or both a `BCC` and `BCCX` instance—on the same external IP. Tracking endpoints by `(ip, port)` and validating magic bytes separately distinguishes which chain each endpoint actually speaks.

## Behavior & Guardrails

* **Search & fallback:** Defaults **Seed Address** without fixed ports so both default ports can be probed. Clearing the box falls back to `_parse_seeds(DEFAULT_SEEDS)`. If the initial queue is empty, or quorum is incomplete, unconfirmed `(ip, port)` entries in `EMERGENCY_FALLBACK_SEEDS` are retried automatically.
* **Dual-keyed endpoint tracking:** Stores probe results and heights by `(ip, port)` so dual-homed hosts never overwrite per-port metadata, while normalizing non-target gossip ports to the probed chain's default port.
* **Quorum gates & diagnostics:** Requires at least 2 confirmed endpoints across 2 distinct confirmed prefixes (`/24` IPv4, `/48` IPv6) with height spread `<= 500` and clock skew `<= 7200s` for **Healthy Quorum**. When degraded, the inspector prints the exact gate(s) missed, DNS-vs-fallback status, and marks confirmed endpoints inline (`# BCC (confirmed)` / `# BCCX (confirmed)`).
* **Confirmation scaling:** Scales the multi-sample (`JITTER_SAMPLES = 3`) confirmation pool with `maximum_peers` (`min(32, max(12, maximum_peers // 4))`) and prioritizes distinct prefixes first so deeper runs do not starve secondary network groups.
* **Longevity guards:** Caps `addr` future timestamps at `4922848000` and bounds `SessionMeshMemory` maps in RAM behind a thread lock.
* **Controls:** `800×640` default and minimum window, clickable emblem + title linking to `https://github.com/ThebCC/chainConnect.network`, 5-run health strip, click-for-details per-port dossier, double-click single-line copy, and chain-tagged `# BCC` / `# BCCX` clipboard output on **Copy Best Peers**.
* **Assurance limit:** A `version` handshake only confirms advertised reachability and metadata; back up `wallet.dat` and your `.conf` files before restarting a node.

## Run from Source

Keep `mesh_verify.py`, `chainconnect.png`, and `chainconnect.ico` together (Python 3.10+ stdlib `tkinter`):

```powershell
python -m py_compile .\mesh_verify.py
python -m unittest discover -s tests -v
python .\mesh_verify.py
```

## Packaging

Builds are configured in `.github/workflows/bitconnectGateway-Peer-To-Peer-Verifier.yml` for Windows, macOS, and Ubuntu/Linux with `SHA256SUMS.txt` on `v*` tags or `workflow_dispatch`.
