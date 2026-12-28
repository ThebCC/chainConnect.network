# scripts/

Zero-infra repository verification, continuity, and alerting helpers for local/CI hygiene.

## Scripts
* `verify_repo.ps1` — PowerShell pre-commit gate running `py_compile`, privacy/schema lints, `peers-*.dat` / `SHA256SUMS` parity tests, JSON feed checks, hygiene checks, and bytecode/git audits.
* `check_repo_hygiene.py` — Verifies `chainconnect-hub.yml` structure (including `history.jsonl` step indentation and single `/feeds/index.html` writer), flags `chainnconnect.network` typos, and catches BCC/BCCX port-magic mismatches.
* `header_continuity.py` — Stdlib rolling-header validator checking `prev_hash` linkage (`fork_suspected`) separately from timestamp drift (`clock_drift_alert`).
* `alert_transition.py` — Computes deduplicated `(chain, state, tip_bucket)` transition keys so stall/recovery notifications stay low-noise.

## Usage
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify_repo.ps1
