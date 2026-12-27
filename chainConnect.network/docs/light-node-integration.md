# Building Free/Low-Cost DApps on BCC & BCCX

1. **Fork & Re-Point Seeds:** Copy `seeds/seeds-bcc.json` and `seeds/seeds-bccx.json`, keeping `chainconnect.network` (or your relay) first and verified community nodes in `fallbacks`.
2. **Health-Check Before Dialing:** Run `sdk/probe_peers.py` in CI, startup scripts, or peerfinder tools so a relay restart falls back cleanly.
3. **Keep State Local & Read-Only:** Indexers, explorers, and game clients should query local/trusted nodes over `127.0.0.1` and avoid exposing RPC through the public relay.
4. **Scale Horizontally:** Add volunteer/community reverse-tunnel relays to `fallbacks` before upgrading VPS compute.
