#!/usr/bin/env python3
"""Build checksums.json, provenance.json, and delta-<ts>.json for chainConnect.network."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    now = datetime.now(timezone.utc)
    ts_compact = now.strftime("%Y%m%dT%H%M%SZ")
    ts_iso = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    tracked_feeds = [
        "p2p-seed/peers.json",
        "p2p-seed/peers-bcc.dat",
        "p2p-seed/peers-bccx.dat",
        "p2p-seed/SHA256SUMS",
        "network-status/health.json",
        "network-status/connections.json",
        "network-status/history.jsonl",
        "block-explorer/data/summary.json",
    ]

    health = load_json(REPO_ROOT / "network-status/health.json")
    peers = load_json(REPO_ROOT / "p2p-seed/peers.json")
    history = health.get("history") or []
    prev_entry = history[-2] if len(history) >= 2 else {}
    curr_entry = history[-1] if history else {}

    files_meta: List[Dict[str, Any]] = []
    for rel in tracked_feeds:
        p = REPO_ROOT / rel
        if not p.exists():
            continue
        stat = p.stat()
        mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
        age_hours = round((now - mtime).total_seconds() / 3600.0, 2)
        files_meta.append({
            "path": rel,
            "sha256": sha256_file(p),
            "size_bytes": stat.st_size,
            "mtime_utc": mtime.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "age_hours": age_hours,
        })

    guard_skipped = {
        ticker: (
            int((peers.get("chains", {}).get(ticker, {}) or {}).get("reachable_count", 0)) == 0
            and int((health.get("chains", {}).get(ticker, {}) or {}).get("relay_verified_count", 0)) > 0
        )
        for ticker in ("BCC", "BCCX")
    }

    checksums_doc = {
        "service": "chainConnect.network/control-plane",
        "generated_at_utc": ts_iso,
        "guard_skipped_zero_peer_overwrite": guard_skipped,
        "files": files_meta,
    }

    deltas_dir = REPO_ROOT / "network-status/deltas"
    deltas_dir.mkdir(parents=True, exist_ok=True)
    delta_doc = {
        "generated_at_utc": ts_iso,
        "previous_timestamp_utc": prev_entry.get("timestamp_utc"),
        "current_timestamp_utc": curr_entry.get("timestamp_utc"),
        "chains": {
            ticker: {
                "prev_tip": (prev_entry.get("chains", {}).get(ticker, {}) or {}).get("consensus_height", 0),
                "curr_tip": (curr_entry.get("chains", {}).get(ticker, {}) or {}).get("consensus_height", 0),
                "prev_reachable": (prev_entry.get("chains", {}).get(ticker, {}) or {}).get("reachable_count", 0),
                "curr_reachable": (curr_entry.get("chains", {}).get(ticker, {}) or {}).get("reachable_count", 0),
                "status": (health.get("chains", {}).get(ticker, {}) or {}).get("status", "UNKNOWN"),
            }
            for ticker in ("BCC", "BCCX")
        },
    }

    (REPO_ROOT / "network-status/checksums.json").write_text(
        json.dumps(checksums_doc, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (deltas_dir / f"delta-{ts_compact}.json").write_text(
        json.dumps(delta_doc, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"[+] Wrote network-status/checksums.json and deltas/delta-{ts_compact}.json")


if __name__ == "__main__":
    main()
