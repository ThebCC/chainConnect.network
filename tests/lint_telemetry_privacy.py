# tests/lint_telemetry_privacy.py
import ipaddress
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def bad_ips(text: str) -> list[str]:
    found = []
    for raw in IP_RE.findall(text):
        try:
            addr = ipaddress.ip_address(raw)
        except ValueError:
            continue
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_unspecified:
            found.append(raw)
    return sorted(set(found))


def main() -> int:
    errors = []
    for rel in ("p2p-seed/peers.json", "network-status/health.json"):
        path = ROOT / rel
        if not path.is_file():
            continue
        raw = path.read_text(encoding="utf-8")
        leaks = bad_ips(raw)
        if leaks:
            errors.append(f"{rel} contains non-public IPv4 literals: {leaks}")

    peers_path = ROOT / "p2p-seed/peers.json"
    if peers_path.is_file():
        data = json.loads(peers_path.read_text(encoding="utf-8"))
        if not data.get("generated_at_utc"):
            errors.append("p2p-seed/peers.json missing generated_at_utc")
        chains = data.get("chains") or {}
        for ticker, port, magic in (("BCC", 9239, "325e6f86"), ("BCCX", 33089, "b8087209")):
            c = chains.get(ticker) or {}
            if c.get("port") != port:
                errors.append(f"{ticker} port mismatch: {c.get('port')} != {port}")
            if str(c.get("magic", "")).lower() != magic:
                errors.append(f"{ticker} magic mismatch: {c.get('magic')} != {magic}")

    if errors:
        for err in errors:
            print(f"[LINT FAIL] {err}")
        return 1
    print("[LINT OK]")
    return 0


if __name__ == "__main__":
    sys.exit(main())
