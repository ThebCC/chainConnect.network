#!/usr/bin/env python3
"""Audit rolling P2P header JSON chunks for epoch/timestamp anomalies."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

MIN_EPOCHS = {
    "BCC": 1451606400,   # Jan 2016
    "BCCX": 1546300800,  # Jan 2019
}


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("block-explorer/data")
    if not root.exists():
        print("  SKIP: block-explorer/data not present locally")
        return 0

    now = int(time.time()) + 7200
    findings: list[str] = []
    for p in sorted(root.rglob("*.json")):
        if p.name == "summary.json":
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        chain = "BCCX" if "bccx" in p.name.lower() or "bccx" in str(p).lower() else "BCC"
        min_ts = MIN_EPOCHS[chain]
        headers = data if isinstance(data, list) else data.get("headers") or []
        bad = 0
        for h in headers:
            if not isinstance(h, dict):
                continue
            ts = h.get("timestamp") or h.get("time")
            if isinstance(ts, (int, float)) and (ts < min_ts or ts > now):
                bad += 1
        if bad:
            findings.append(f"{p.relative_to(root)}: {bad} out-of-range header timestamps for {chain}")

    if findings:
        print("  WARN: Header bounds check:")
        for f in findings:
            print(f"    - {f}")
    else:
        print("  OK: Header timestamp bounds clean (or no header arrays found)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
