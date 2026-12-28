#!/usr/bin/env python3
"""Repository hygiene check for workflow layout, typos, constants, and release paths."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    wf_path = ROOT / ".github/workflows/chainconnect-hub.yml"
    if wf_path.exists():
        wf = wf_path.read_text(encoding="utf-8")
        if "\n      - name: Append sweep snapshot to network-status/history.jsonl\n" not in wf:
            errors.append("history.jsonl step indentation mismatch in chainconnect-hub.yml")
        if wf.count('(feeds_dir / "index.html").write_text(') != 1:
            errors.append("expected exactly one /feeds/index.html writer in chainconnect-hub.yml")

    if (ROOT / "p2p-seed/SHA256SUMS.txt").exists():
        errors.append("stray p2p-seed/SHA256SUMS.txt present; keep canonical p2p-seed/SHA256SUMS only")

    scan_roots = ["README.md", "STATUS.md", "SECURITY.md", "CONTRIBUTING.md", "SUPPORT.md",
                  "bitconnect.conf", "bitconnectx.conf", "setup.ps1", "setup.sh",
                  "docker", "dns-seeder", "overlay-relays", ".github/workflows/chainconnect-hub.yml"]
    for rel in scan_roots:
        p = ROOT / rel
        if not p.exists():
            continue
        files = [p] if p.is_file() else [f for f in p.rglob("*") if f.is_file()]
        for f in files:
            try:
                txt = f.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            if "chainnconnect.network" in txt:
                errors.append(f"{f.relative_to(ROOT)}: typo chainnconnect.network")
            if re.search(r"\b33089\b.*325e6f86|\bb8087209\b.*\b9239\b", txt):
                errors.append(f"{f.relative_to(ROOT)}: possible BCC/BCCX port-magic cross-wire")

    rel_wf = ROOT / ".github/workflows/bitconnectGateway-Peer-To-Peer-Verifier.yml"
    if rel_wf.exists():
        rel_txt = rel_wf.read_text(encoding="utf-8")
        if "chainConnect.network - " in rel_txt:
            warnings.append("bitconnectGateway-Peer-To-Peer-Verifier.yml still references legacy spaced folder path")

    if (ROOT / "chainConnect.network").is_dir():
        warnings.append("nested chainConnect.network/ subfolder exists; confirm intentional mirror or remove")

    for w in warnings:
        print(f"  WARN: {w}")
    if errors:
        print("Scan failed:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    print("  OK: YAML structure, typos, checksums, and BCC/BCCX constants")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
