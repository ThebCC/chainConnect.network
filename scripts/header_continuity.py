#!/usr/bin/env python3
"""Zero-dependency rolling header-chain continuity & clock-skew check."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def check_chain_headers(headers: list[dict[str, Any]], max_skew_seconds: int = 7200) -> dict[str, Any]:
    """Validate prev_hash linkage and distinguish forks/reorgs from clock skew."""
    link_breaks: list[dict[str, Any]] = []
    skew_flags: list[dict[str, Any]] = []

    for idx in range(1, len(headers)):
        prev_hdr = headers[idx - 1]
        cur_hdr = headers[idx]

        prev_hash = prev_hdr.get("hash") or prev_hdr.get("block_hash")
        cur_prev = cur_hdr.get("prev_hash") or cur_hdr.get("previousblockhash")
        height = cur_hdr.get("height", idx)

        if prev_hash and cur_prev and prev_hash != cur_prev:
            link_breaks.append({
                "height": height,
                "expected_prev_hash": prev_hash,
                "observed_prev_hash": cur_prev,
            })

        prev_ts = prev_hdr.get("timestamp") or prev_hdr.get("time")
        cur_ts = cur_hdr.get("timestamp") or cur_hdr.get("time")
        if isinstance(prev_ts, (int, float)) and isinstance(cur_ts, (int, float)):
            delta = int(cur_ts - prev_ts)
            if abs(delta) > max_skew_seconds:
                skew_flags.append({
                    "height": height,
                    "delta_seconds": delta,
                    "threshold_seconds": max_skew_seconds,
                })

    return {
        "checked_headers": len(headers),
        "fork_suspected": len(link_breaks) > 0,
        "clock_drift_alert": len(skew_flags) > 0,
        "link_break_count": len(link_breaks),
        "skew_flag_count": len(skew_flags),
        "link_breaks": link_breaks[:25],
        "skew_flags": skew_flags[:25],
    }


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python scripts/header_continuity.py <headers.json>", file=sys.stderr)
        return 2
    payload = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    headers = payload.get("headers") if isinstance(payload, dict) else payload
    if not isinstance(headers, list):
        raise SystemExit("Expected a JSON list or {'headers': [...]} object.")
    report = check_chain_headers(headers)
    print(json.dumps(report, indent=2))
    return 1 if report["fork_suspected"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
