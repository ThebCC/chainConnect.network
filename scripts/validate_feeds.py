#!/usr/bin/env python3
"""Stdlib contract & privacy validator for static /feeds/ JSON payloads."""
from __future__ import annotations

import ipaddress
import json
import sys
from pathlib import Path
from typing import Any

REQUIRED_FILES = [
    "p2p-seed/peers.json",
    "network-status/health.json",
    "network-status/connections.json",
]


def _contains_private_ip(obj: Any) -> bool:
    if isinstance(obj, str):
        candidate = obj.split(":", 1)[0].strip("[]")
        try:
            addr = ipaddress.ip_address(candidate)
            return addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved
        except ValueError:
            return False
    if isinstance(obj, dict):
        return any(_contains_private_ip(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_contains_private_ip(v) for v in obj)
    return False


def validate_feed_dir(root: Path) -> list[str]:
    issues: list[str] = []
    for rel in REQUIRED_FILES:
        p = root / rel
        if not p.exists():
            continue
        data = json.loads(p.read_text(encoding="utf-8"))
        if _contains_private_ip(data):
            issues.append(f"{rel}: private/loopback/link-local IP detected")
        if rel.endswith("peers.json") and isinstance(data, dict):
            chains = data.get("chains") or {}
            for ticker in ("BCC", "BCCX"):
                if ticker not in chains:
                    issues.append(f"{rel}: missing chains.{ticker}")
                elif not isinstance((chains[ticker] or {}).get("public_opt_in_peers", []), list):
                    issues.append(f"{rel}: chains.{ticker}.public_opt_in_peers must be a list")
    return issues


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    issues = validate_feed_dir(root)
    if issues:
        print("Feed contract failed:\n  " + "\n  ".join(issues), file=sys.stderr)
        return 1
    print("  OK: Feed contract & zero-private-IP checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
