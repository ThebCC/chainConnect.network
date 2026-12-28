# Free-Tier Relay, Source Bootstrap & Verification Guide

## Chain Isolation
* **BitConnect (BCC):** TCP `9239`, magic `325e6f86`, `bitconnect.conf` (`addnode=chainconnect.network`).
* **BitConnectX (BCCX):** TCP `33089`, magic `b8087209`, `bitconnectx.conf` (`addnode=chainconnect.network`).

## Zero-Budget Topology
* The OCI relay (`193.123.187.215`) acts strictly as a lightweight TCP forwarder (`0.0.0.0:9239` / `0.0.0.0:33089`) back to the operator's laptop reverse tunnel—no paid cloud full-node daemons.
* Fresh source builds wire `addnode=chainconnect.network` plus static `p2p-seed` / `dns-seeder` fallbacks so relay restarts do not brick discovery.

## Peer Capability & Quarantine States
`dns_only` -> `tcp_open` -> `magic_verified` -> `handshake_ok` -> `quarantined`
* Score diversity across `/16` IPv4 prefixes, `/48` IPv6 prefixes, and ASNs where available.
* Surface runner/NAT limits explicitly (`runner_no_ipv6`, `ECONNREFUSED`, `10061`) instead of treating them as chain splits.

## Proof-of-Stranger Checklist
1. Confirm third-party peers (outside LAN/cellular tests) stay connected on `9239` and `33089`.
2. Verify zero cross-chain magic/port bleed.
3. Bounce the tunnel once and confirm fallback to `p2p-seed` / `dns-seeder` artifacts.
## Detached Signatures & Setup Backups
* Before modifying %APPDATA% or ~/.bitconnect*, back up existing .conf files and validate with --dry-run / --verify-only where supported by setup.ps1 and setup.sh.
* For immutable * releases, pair SHA256SUMS.txt and provenance.json with an optional detached signature (minisign -Sm SHA256SUMS.txt or gpg --armor --detach-sign SHA256SUMS.txt).
