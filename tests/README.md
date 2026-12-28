
---

### 5. `tests/README.md`
```markdown
# tests/

Lightweight standard-library verification suites for privacy, schema parity, and bootstrap artifacts.

## Suites
* `lint_telemetry_privacy.py` — Enforces zero-IP-retention/privacy rules and schema guardrails on telemetry outputs.
* `test_peers_dat_roundtrip.py` — Validates `peers-bcc.dat` and `peers-bccx.dat` round-trip decoding and checksum parity against `p2p-seed/SHA256SUMS`.

## Running
```powershell
python -m py_compile tests/lint_telemetry_privacy.py tests/test_peers_dat_roundtrip.py
python tests/lint_telemetry_privacy.py
python tests/test_peers_dat_roundtrip.py
