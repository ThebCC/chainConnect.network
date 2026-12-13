# Dual-Chain P2P Mesh Crawler (`p2p-seed`)

**Automated, zero-dependency P2P discovery, consensus telemetry, and binary `peers.dat` generator for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`).**

This module verifies that both networks are active, tracks current consensus block heights without collecting or publishing residential node IP addresses, and builds ready-to-drop binary `peers.dat` address books for instant cold-start peer selection.

---

## Generated Outputs

- **[`peers.json`](./peers.json)** — Machine-readable snapshot containing probed node counts, reachable peer counts, consensus block heights, and anonymized client version counts.
- **[`nodes.txt`](./nodes.txt)** — Ready-to-use `addnode=` seed list anchored by `chainconnect.network` (plus any explicitly opted-in public infrastructure nodes).
- **[`peers-bcc.dat`](./peers-bcc.dat)** — Pre-serialized binary `CAddrMan` database for Original BitconnectCoin (`BCC`, magic `32 5e 6f 86`, port `9239`). Copy to your `BitConnect` data directory as `peers.dat`.
- **[`peers-bccx.dat`](./peers-bccx.dat)** — Pre-serialized binary `CAddrMan` database for BitconnectX (`BCCX`, magic `b8 08 72 09`, port `33089`). Copy to your `BitConnectX` data directory as `peers.dat`.

---

## Wire-Protocol Parameters

| Parameter | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Mainnet P2P Port** | `9239` | `33089` |
| **Network Magic (`pchMessageStart`)** | `32 5E 6F 86` | `B8 08 72 09` |
| **Protocol Version** | `60013` | `60013` |
| **`CAddress` Format** | 30-byte (`nTime` included) | 30-byte (`nTime` included) |

---

## Privacy & Data Minimization

- **Zero Residential IP Retention:** Discovered peer IP addresses are verified strictly in ephemeral memory to calculate reachability, client version distribution, and consensus block height, then immediately discarded before writing any files.
- **Explicit Opt-In Only (`chainconnect-public`):** Third-party endpoints are **never** written to `peers.json`, `nodes.txt`, `peers-*.dat`, or Git commit history unless a dedicated node operator explicitly advertises `uacomment=chainconnect-public` in their P2P `version` user agent.
- **Read-Only Wire Probing:** Advertises `services=0` (`NODE_NONE`) and `relay=False`, performs only `version` -> `verack` -> `getaddr`, and never downloads blocks, relays transactions, or touches local wallet files.

---

## Public Infrastructure Node Opt-In

If you run an always-on VPS or dedicated community seed node and want your endpoint listed alongside `chainconnect.network` in [`nodes.txt`](./nodes.txt), [`peers.json`](./peers.json), and the generated `peers-*.dat` snapshots, add both lines to your `bitconnect.conf` or `bitconnectx.conf`:

    listen=1
    uacomment=chainconnect-public

---

## Running Locally

Requires **Python 3.10+** with **zero external dependencies** (standard library only):

    python p2p-seed/crawler.py
    python p2p-seed/build_peers.py