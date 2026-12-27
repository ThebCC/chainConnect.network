from pathlib import Path
import re

wf = Path(".github/workflows/chainconnect-hub.yml").read_text(encoding="utf-8")
assert "\n      - name: Append sweep snapshot to network-status/history.jsonl\n" in wf, "history.jsonl step indentation mismatch"
assert wf.count('(feeds_dir / "index.html").write_text(') == 1, "expected single /feeds/index.html writer"

targets = [
    "README.md", "STATUS.md", "SECURITY.md", "CONTRIBUTING.md",
    "bitconnect.conf", "bitconnectx.conf", ".github/workflows/chainconnect-hub.yml"
]
bad = []
for rel in targets:
    p = Path(rel)
    if not p.exists():
        continue
    txt = p.read_text(encoding="utf-8")
    if "chainnconnect.network" in txt:
        bad.append(f"{rel}: typo chainnconnect.network")
    if re.search(r"\b33089\b.*325e6f86|\bb8087209\b.*\b9239\b", txt):
        bad.append(f"{rel}: possible BCC/BCCX port-magic cross-wire")

if bad:
    raise SystemExit("Scan failed:\n  " + "\n  ".join(bad))
print("  OK: YAML structure, typos, and BCC/BCCX constants")