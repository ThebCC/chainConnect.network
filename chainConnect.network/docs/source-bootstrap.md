# Source-Build Bootstrap & Fallback Wiring

Both **BCC** (`9239`, magic `325e6f86`) and **BCCX** (`33089`, magic `b8087209`) should treat `chainconnect.network` as the primary relay target and fall back to repository seed manifests when a relay restarts.

## Canonical Fallback Sources
1. **Repo Seed Manifest:** `p2p-seed/peers.json` (consumed by `network-status/render_status.py` and peerfinder/bootstrap scripts).
2. **Underpin Seed Files:** `seeds/seeds-bcc.json` and `seeds/seeds-bccx.json`.
3. **DNS Seeder / Config Fallback:** Keep `addnode=chainconnect.network:<port>` plus verified community fallback peers in `.conf` templates so source builds do not brick on a single-host restart.

## Post-Commit Verification Sequence
1. Run `bash relay-vm/verify-relay.sh` on the relay VM to confirm `9239` and `33089` listeners, active sockets, and IPv6 status.
2. Run `python peer-helper/peer_helper.py --once` from the repo root to confirm live/capsule parity.
3. Confirm the reconnect wrapper recovers the SSH `-R` tunnel and check `getpeerinfo` on the local laptop node.
