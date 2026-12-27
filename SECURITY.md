<!-- SECURITY.md -->
# Security & Privacy Policy

`chainConnect.network` provides watch-only P2P discovery, static telemetry, and bootstrap verification for **BitConnect (BCC)** (`9239`, magic `325e6f86`) and **BitConnectX (BCCX)** (`33089`, magic `b8087209`).

## Guardrails
- Zero `wallet.dat` reads, writes, or key handling.
- Zero RPC passwords or daemon control credentials.
- Zero non-opt-in residential IP retention.
- Strict chain isolation across ports, magic bytes, `.conf` templates, and `peers-*.dat` files.

## Checksum Verification
```powershell
Get-FileHash .\p2p-seed\peers-bcc.dat -Algorithm SHA256
Get-FileHash .\p2p-seed\peers-bccx.dat -Algorithm SHA256