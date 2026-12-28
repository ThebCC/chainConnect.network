#!/usr/bin/env python3
"""Emit compact provenance.json for immutable v* release bundles."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def git_sha() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        return out
    except Exception:
        return "unknown"


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: python scripts/write_provenance.py <out.json> <artifact1> [artifact2...]", file=sys.stderr)
        return 2
    out_path = Path(sys.argv[1])
    artifacts = []
    for raw in sys.argv[2:]:
        p = Path(raw)
        if p.exists() and p.is_file():
            digest = hashlib.sha256(p.read_bytes()).hexdigest()
            artifacts.append({"name": p.name, "size_bytes": p.stat().st_size, "sha256": digest})

    payload = {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit_sha": git_sha(),
        "tag": os.environ.get("RELEASE_TAG", ""),
        "python_version": sys.version.split()[0],
        "platform": f"{platform.system().lower()}-{platform.machine().lower()}",
        "artifacts": artifacts,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
