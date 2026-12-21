<div align="center">

<img src="chainconnect.png" alt="chainConnect.network Emblem" width="84" />

# chainConnect.network - Dual-Chain Capsule & Peer Helper

**Read-only capsule, `blk*.dat` tail, and opt-in P2P workbench for BitConnect (BCC) and BitConnectX (BCCX)**

</div>

`peer_helper.py` is a desktop and CLI workbench for inspecting dual-chain capsules, reading local `blk*.dat` tails, and running opt-in P2P probes against `chainconnect.network`[cite: 54]. It starts in an offline RAM-only mode, keeps `wallet.dat` out of reach, and does not write config files automatically[cite: 54].

## Safety & Scope

* **Tier 0 (default):** Offline capsule checks, SPV-style header math, PoS replay metrics, and read-only (`"rb"`) `blk*.dat` tail scans with zero sockets[cite: 54].
* **Tier 1+ (opt-in):** Outbound TCP probes (`version`, `verack`, `ping`, `getaddr`) with configurable timeouts and an optional 2nd-hop cap[cite: 54].
* **Config & wallet boundaries:** Generates `addnode=` previews (`bitconnect.conf` and `bitconnectx.conf`), never opens `wallet.dat`, and keeps `server=0` in safe-observer snippets[cite: 54].
* **Proof limits:** Wire checks confirm framing, checksums, clock skew, RTT, and gossip—not full-node UTXO, script, or PoS kernel validity[cite: 54].

## Chains & Config Mapping

| Chain | Port | Magic | Protocol | Config File |
| :--- | :--- | :--- | :--- | :--- |
| **BitConnect (BCC)** | `9239` | `325e6f86` | `60013` | `bitconnect.conf` |
| **BitConnectX (BCCX)** | `33089` | `b8087209` | `60013` | `bitconnectx.conf` |[cite: 54]

Example `addnode=` output from the `safe_observer` profile:

```ini
server=0
listen=0
addnode=chainconnect.network:9239
```[cite: 54]

## What's Inside

* **GUI (`1280×880` Tkinter):** Six tier views covering capsule/SPV lab, multi-vantage probing, wire/eclipse telemetry with sparklines, receipts/signing/bundles, `.conf` & registry tools, and a redacted doctor card[cite: 54].
* **CLI flags:** `--self-test`, `--once`, `--conf`, `--doctor-card`, `--verify-capsule`, `--diff-capsule`, `--blk-tail`, `--verify-headers-hex`, `--dissect-hex`, `--sample-replay`, `--receipt`, `--verify-receipt`, `--export-bundle`, and `--registry`[cite: 54].
* **Optional signing:** HMAC-SHA256 is built in; Ed25519 verification requires `cryptography`[cite: 54].

## Run From Source

```bash
python peer_helper.py --self-test
python peer_helper.py --blk-tail /path/to/blk0001.dat
python peer_helper.py --once --conf BCC
python peer_helper.py
```[cite: 54]
