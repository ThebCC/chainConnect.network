# Fast-Sync Bootstrap Archives (`bootstrap-archives`)

**Verified blockchain snapshot packaging and restoration guide for Original BitconnectCoin (`BCC`) and BitconnectX (`BCCX`).**

Syncing a legacy node from block `0` over P2P can take hours or stall on historical checkpoints. Extracting a verified `blk*.dat` + `txleveldb/` snapshot lets a fresh node reach the live tip in minutes.

---

## ⚠️ Safety Rules Before Restoring

1. **Close your wallet completely** (`bitconnect-qt` / `bitconnectd`) before touching your data directory.
2. **Back up `wallet.dat` first** to a safe location.
3. Official `chainConnect.network` bootstrap archives **never** include `wallet.dat`, `bitconnect.conf`, `bitconnectx.conf`, or `peers.dat`.

---

## Restoring a Snapshot

### 1. Locate Your Data Directory
* **Windows:** `%APPDATA%\BitConnect` (or `%APPDATA%\BitConnectX`)
* **Linux:** `~/.bitconnect` (or `~/.bitconnectx`)
* **macOS:** `~/Library/Application Support/BitConnect` (or `BitConnectX`)

### 2. Verify the SHA-256 Checksum
Compare your downloaded `.zip` archive against [`checksums.sha256`](checksums.sha256):

**Windows (PowerShell):**
```powershell
Get-FileHash .\bcc-bootstrap-YYYY-MM-DD.zip -Algorithm SHA256
```

**Linux / macOS:**
```bash
sha256sum bcc-bootstrap-YYYY-MM-DD.zip
```

### 3. Extract & Launch
1. Inside your data directory, delete or move any incomplete `blk0001.dat` and `txleveldb/` folder (keep `wallet.dat` and your `.conf` file!).
2. Extract the archive contents (`blk0001.dat` and `txleveldb/`) directly into your data directory.
3. Start `bitconnect-qt` or `bitconnectd`—the wallet will verify the local chain and sync only the newest blocks from peers.

---

## Creating a Clean Snapshot (`pack_bootstrap.py`)

Node operators with a fully synced node can generate a clean, wallet-free snapshot archive:

1. Shut down `bitconnect-qt` / `bitconnectd` cleanly.
2. Run:
   ```bash
   python3 pack_bootstrap.py --chain bcc
   ```
3. Upload the generated `bcc-bootstrap-YYYY-MM-DD.zip` to a **GitHub Release** (which supports files up to 2 GB) and record its hash in [`checksums.sha256`](checksums.sha256).
