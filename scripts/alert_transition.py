#!/usr/bin/env python3
"""Zero-noise transition key and payload formatter for Discord webhook alerts."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def tip_bucket(tip: Any, bucket_size: int = 10) -> str:
    if not isinstance(tip, int) or tip < 0:
        return "unknown"
    return str((tip // bucket_size) * bucket_size)


def build_transition_key(chain: str, state: str, tip: Any, bucket_size: int = 10) -> tuple[str, str, str]:
    return (chain.upper(), str(state).upper(), tip_bucket(tip, bucket_size=bucket_size))


def evaluate_alert_transitions(
    previous_state: dict[str, dict[str, Any]],
    current_chains: dict[str, dict[str, Any]],
    bucket_size: int = 10,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    alerts: list[dict[str, Any]] = []
    next_state: dict[str, dict[str, Any]] = {}

    for ticker in ("BCC", "BCCX"):
        cur = current_chains.get(ticker) or {}
        state = str(cur.get("status") or cur.get("state") or "UNKNOWN").upper()
        tip = cur.get("consensus_tip")
        if tip is None:
            tip = cur.get("best_height")

        key = build_transition_key(ticker, state, tip, bucket_size=bucket_size)
        prev = previous_state.get(ticker) or {}
        prev_key = tuple(prev.get("key") or ())

        next_state[ticker] = {
            "key": list(key),
            "status": state,
            "tip": tip,
        }

        if not prev_key:
            if state != "ONLINE":
                alerts.append({
                    "event": "INITIAL_NON_ONLINE",
                    "chain": ticker,
                    "state": state,
                    "tip": tip,
                    "key": list(key),
                })
            continue

        if key != prev_key:
            prev_state_name = str(prev.get("status") or "UNKNOWN").upper()
            event = "RECOVERED" if (prev_state_name != "ONLINE" and state == "ONLINE") else "TRANSITION"
            alerts.append({
                "event": event,
                "chain": ticker,
                "from_state": prev_state_name,
                "to_state": state,
                "tip": tip,
                "key": list(key),
            })

    return alerts, next_state


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python scripts/alert_transition.py <state.json> <health.json>", file=sys.stderr)
        return 2
    state_path = Path(sys.argv[1])
    health_path = Path(sys.argv[2])
    prev_state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    health = json.loads(health_path.read_text(encoding="utf-8"))
    chains = health.get("chains") or {}
    alerts, next_state = evaluate_alert_transitions(prev_state, chains)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(next_state, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"alerts": alerts, "state": next_state}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
