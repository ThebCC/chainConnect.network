
```markdown
<!-- CONTRIBUTING.md -->
# Contributing to chainConnect.network

- Keep changes scoped to **BCC** (`9239`, `325e6f86`) and **BCCX** (`33089`, `b8087209`).
- Preserve offline-safe, zero-wallet, zero-IP-retention guarantees; never add fabricated APY or yield claims.
- Opt-in public peer listings require `uacomment=chainconnect-public`.
- Run local checks before opening a PR:
  - `python -m unittest discover -s tests -p "test_*.py"`
  - `python tests/lint_telemetry_privacy.py`
