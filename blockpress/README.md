# BlockPress (v1.2)

Zero-server static snapshot publisher for **chainConnect.network**, generating dual-chain explorer bundles from local `blk0001.dat` files for **BitconnectCoin (BCC)** and **BitconnectX (BCCX)**.

## Guarantees
- **Read-only flat-file scan:** Opens `blk0001.dat` strictly in `"rb"` tail mode.
- **Zero RPC / zero sockets during generation:** No daemon connection, no `server=1`, no `wallet.dat` access, and no IP retention.
- **Opt-in mesh overlay:** `index.html` works completely offline; fetching `peers.json` and `health.json` from GitHub Raw only happens if clicked.

Block hashes are Scrypt, as both chains use.

## Chain Profiles
| Chain | Port | Wire Magic | Data File |
| :--- | :--- | :--- | :--- |
| **BCC** | `9239` | `325e6f86` | `blk0001.dat` |
| **BCCX** | `33089` | `b8087209` | `blk0001.dat` |

## Generate a Snapshot
From `blockpress/`:

```powershell
python blockpress.py `
  --bcc-blk "$env:APPDATA\BitConnect\blk0001.dat" `
  --bccx-blk "$env:APPDATA\BitConnectX\blk0001.dat" `
  --out dist

Outputs written to dist/:
snapshot.json — Dual-chain tail telemetry, size-anomaly flags, and byte-offset block proofs
index.html — Self-contained static explorer (light/dark toggle, search, anomaly filter, JSON download, expandable header inspector)
snapshot.sha256 — SHA-256 digests for snapshot.json and index.html

cd dist
Get-FileHash .\snapshot.json, .\index.html -Algorithm SHA256
Get-Content .\snapshot.sha256