# Requirements Matrix (0-10)

| ID | Requirement | Underpin Implementation | Verification |
| :--- | :--- | :--- | :--- |
| 0 | VM is TCP relay/forwarder; local laptop is seed/upload peer | `relay-vm/` + `local-node/start-reverse-tunnel.*` | `ss -tlnp` on relay; local node `getpeerinfo` |
| 1 | `addnode=chainconnect.network` works in `.conf` | `local-node/bitconnect.conf.example`, `bitconnectx.conf.example` | Isolated test datadir boot |
| 2 | Light nodes boot from source via relay | `docs/dapp-integration.md` + `seeds/*.json` | Header/peer sync check |
| 3 | Full nodes boot from source via relay | `local-node/*.conf.example` | Outbound peer + block height check |
| 4 | Bidirectional blockchain traffic | SSH `-R` forwarding on `9239` & `33089` | `ss -tn` `ESTAB` sockets on both ports |
| 5 | Apps & nodes run freely | `sdk/probe_peers.py` + peerfinder configs | Off-LAN & cellular auto-connect tests |
| 6 | BCC & BCCX only | Port split (`9239` / `33089`) & separate seed files | Config & socket audit |
| 7 | Upstream repo compatibility | `github.com/bitconnectCoin/bitconnectCoin` & `bitconnectX` | Magic bytes & protocol version check |
| 8 | Verifiable chain isolation | Separate ports, configs, no shared state/APY claims | Code/UI & config review |
| 9 | Graceful degradation | `seeds/seeds-bcc.json`, `seeds/seeds-bccx.json`, `probe_peers.py` | Relay restart with fallback active |
| 10 | Safe telemetry & abuse guardrails | `relay-vm/firewalld-setup.sh`, `nftables-guard.conf` | `nft list ruleset` & counter checks |
