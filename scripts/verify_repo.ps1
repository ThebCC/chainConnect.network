# scripts/verify_repo.ps1 — zero-infra, watch-only pre-commit gate
$ErrorActionPreference = "Stop"

Write-Host "== 1. Python syntax checks =="
python -m py_compile tests/lint_telemetry_privacy.py tests/test_peers_dat_roundtrip.py scripts/check_repo_hygiene.py scripts/header_continuity.py scripts/alert_transition.py

Write-Host "== 2. Privacy & schema lint =="
python tests/lint_telemetry_privacy.py

Write-Host "== 3. peers-*.dat round-trip & SHA256SUMS parity =="
if (Test-Path "p2p-seed/SHA256SUMS.txt") {
  throw "Remove stray p2p-seed/SHA256SUMS.txt duplicate; canonical file is p2p-seed/SHA256SUMS."
}
python tests/test_peers_dat_roundtrip.py

Write-Host "== 4. JSON feed parse checks =="
foreach ($f in @(
  "p2p-seed/peers.json",
  "network-status/health.json",
  "network-status/connections.json"
)) {
  if (Test-Path $f) {
    python -c "import json, sys; json.load(open(sys.argv[1], encoding='utf-8'))" $f
    Write-Host "  OK: $f"
  }
}

Write-Host "== 5. YAML, chain-constant & typo scan =="
python scripts/check_repo_hygiene.py

Write-Host "== 6. Bytecode & Git audit =="
$trackedPyc = git ls-files "*.pyc"
if ($trackedPyc) {
  throw "Tracked bytecode found in git index: $($trackedPyc -join ', ')"
}
git status --short
