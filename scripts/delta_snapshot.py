#!/usr/bin/env python3
"""Emit compact JSON diffs (delta-<ts>.json) between consecutive telemetry snapshots."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any


def build_delta(prev: dict[str, Any], curr: dict[str, Any]) -> dict[str, Any]:
    changes: dict[str, dict[str, Any]] = {}
    keys = sorted(set(prev.keys()) | set(curr.keys()))
    for k in keys:
        if prev.get(k) != curr.get(k):
            changes[k] = {"from": prev.get(k), "to": curr.get(k)}
    raw = json.dumps(changes, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return {
        "schema_version": 1,
        "changed_keys": list(changes.keys()),
        "delta_sha256": hashlib.sha256(raw).hexdigest(),
        "changes": changes,
    }


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: python scripts/delta_snapshot.py <prev.json> <curr.json> <out.json>", file=sys.stderr)
        return 2
    prev = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    curr = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    delta = build_delta(prev, curr)
    out = Path(sys.argv[3])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(delta, indent=2) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
