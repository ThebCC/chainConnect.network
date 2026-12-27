# chainconnect-sdk (Headless CLI & SDK)

Zero-dependency Python CLI and SDK for **light nodes**, **peerfinders**, **explorers**, and **decentralised applications** targeting **BitConnect (BCC, `9239`)** and **BitConnectX (BCCX, `33089`)** through `chainconnect.network`.

## Design Constraints
- **Zero cloud daemons & zero cost:** Consumes TCP relays, static seed JSONs, and fallback peers without requiring paid cloud nodes.
- **Strict chain isolation:** Separate ports (`9239` vs `33089`), magic bytes (`325e6f86` vs `b8087209`), and config templates.
- **No custody / no telemetry:** Watch-only wire checks (`version`, `verack`, `ping`, `getaddr`); no wallets, keys, RPC passwords, or APY claims.
- **Stdlib only:** Runs on Python 3.9+ with no `pip` dependencies.

## CLI Examples
```bash
# Probe relay + fallback seeds for BCC and output JSON
python -m chainconnect_sdk probe --chain BCC --json

# Rank endpoints and emit a verified .conf snippet
python -m chainconnect_sdk conf --chain BCCX --seed-file seeds-bccx.json

# Write a light-client bootstrap manifest
python -m chainconnect_sdk manifest --out bootstrap.json
```

## SDK Usage
```python
from chainconnect_sdk import ChainConnectClient

client = ChainConnectClient()
report = client.probe_chain("BCC")
conf_text = client.render_conf("BCC", report)
```
