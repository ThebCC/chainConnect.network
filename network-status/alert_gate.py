#!/usr/bin/env python3
"""Compute zero-noise (chain, state, tip_bucket) transition keys for Discord webhooks."""

import json
import sys
from pathlib import Path
from typing import Any, Dict, List


def tip_bucket(height: int, bucket_size: int = 10) -> int:
    return max(0, int(height)) // bucket_size


def build_keys(health: Dict[str, Any], bucket_size: int = 10) -> Dict[str, str]:
    chains = health.get("chains") or {}
    out: Dict[str, str] = {}
    for ticker in ("BCC", "BCCX"):
        c = chains.get(ticker) or {}
        state = str(c.get("status") or "UNKNOWN").upper()
        tip = int(c.get("consensus_height") or 0)
        out[ticker] = f"{ticker}:{state}:b{tip_bucket(tip, bucket_size)}"
    return out


def diff_transitions(prev_keys: Dict[str, str], curr_keys: Dict[str, str]) -> List[Dict[str, str]]:
    events: List[Dict[str, str]] = []
    for ticker in ("BCC", "BCCX"):
        prev = prev_keys.get(ticker, "")
        curr = curr_keys.get(ticker, "")
        if curr and curr != prev:
            events.append({"chain": ticker, "previous": prev or "NONE", "current": curr})
    return events


def main() -> None:
    health_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("network-status/health.json")
    state_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("network-status/.alert_state.json")

    health = json.loads(health_path.read_text(encoding="utf-8"))
    curr_keys = build_keys(health)
    prev_keys = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}

    events = diff_transitions(prev_keys, curr_keys)
    state_path.write_text(json.dumps(curr_keys, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"transitions": events, "keys": curr_keys}, indent=2))


if __name__ == "__main__":
    main()
