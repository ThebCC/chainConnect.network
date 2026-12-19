#!/usr/bin/env python3
"""
Desktop-first snapshot + STATUS.md updater for chainConnect.network.
Runs crawler.py and build_peers.py locally, writes SHA256SUMS for .dat exports,
and updates STATUS.md while preserving its layout and prepending sweep history.
"""

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SEED_DIR = REPO_ROOT / "p2p-seed"
PEERS_JSON = SEED_DIR / "peers.json"
STATUS_MD = REPO_ROOT / "STATUS.md"


def write_dat_checksums(seed_dir: Path) -> Path:
    targets = ("peers-bcc.dat", "peers-bccx.dat")
    lines = []
    for name in targets:
        path = seed_dir / name
        if path.exists():
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {name}")
    sums_path = seed_dir / "SHA256SUMS"
    sums_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8", newline="\n")
    return sums_path


def fmt_stage_summary(chain: dict) -> str:
    summary = chain.get("stage_summary") or {}
    if not isinstance(summary, dict) or not summary:
        return "not recorded yet"
    active = [f"{k}={v}" for k, v in summary.items() if isinstance(v, (int, float)) and v > 0]
    return ", ".join(active) if active else "all zero"


def run_step(args: list[str], extra_env: dict[str, str] | None = None) -> None:
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    subprocess.run([sys.executable, *args], cwd=REPO_ROOT, env=env, check=True)


def fmt_map(d: dict) -> str:
    if not d:
        return "_None reported_"
    return ", ".join(f"`{k}` ({v})" for k, v in d.items())


def parse_prev_tip(md: str, col_index: int) -> int:
    m = re.search(r"\|\s*`[^`]+`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|", md)
    if not m:
        return 0
    return int(m.group(col_index))


def main() -> None:
    debug = os.environ.get("CHAINCONNECT_DEBUG_PEERS", "0")
    run_step(["p2p-seed/crawler.py"], {"CHAINCONNECT_DEBUG_PEERS": debug})
    run_step(["p2p-seed/build_peers.py"])

    sums_path = write_dat_checksums(SEED_DIR)
    print(f"[+] Wrote {sums_path.name} ({sums_path})")

    snap = json.loads(PEERS_JSON.read_text(encoding="utf-8"))
    ts = snap.get("generated_at_utc", "")
    chains = snap.get("chains", {})
    bcc = chains.get("BCC", {})
    bccx = chains.get("BCCX", {})

    bcc_ok = int(bcc.get("reachable_count", 0))
    bccx_ok = int(bccx.get("reachable_count", 0))
    bcc_tip = int(bcc.get("consensus_height", 0))
    bccx_tip = int(bccx.get("consensus_height", 0))

    bcc_stage = fmt_stage_summary(bcc)
    bccx_stage = fmt_stage_summary(bccx)

    existing = STATUS_MD.read_text(encoding="utf-8") if STATUS_MD.exists() else ""
    prev_bcc_tip = parse_prev_tip(existing, 1)
    prev_bccx_tip = parse_prev_tip(existing, 3)

    bcc_delta = f"+{max(0, bcc_tip - prev_bcc_tip)}" if prev_bcc_tip else "+0"
    bccx_delta = f"+{max(0, bccx_tip - prev_bccx_tip)}" if prev_bccx_tip else "+0"

    bcc_t = bcc.get("transport_breakdown", {})
    bccx_t = bccx.get("transport_breakdown", {})

    bcc_badge_color = "brightgreen" if bcc_ok > 0 else "lightgrey"
    bccx_badge_color = "brightgreen" if bccx_ok > 0 else "lightgrey"
    bcc_status = "REACHABLE (DESKTOP)" if bcc_ok > 0 else "UNREACHABLE"
    bccx_status = "REACHABLE (DESKTOP)" if bccx_ok > 0 else "UNREACHABLE"

    history_rows: list[str] = []
    if bcc_ok > 0 or bccx_ok > 0:
        history_rows.append(
            f"| `{ts}` | `{bcc_tip}` | `{bcc_ok}` | `{bccx_tip}` | `{bccx_ok}` |"
        )
    for m in re.finditer(
        r"\|\s*`([^`]+)`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|\s*`(\d+)`\s*\|",
        existing,
    ):
        row_ts, bt, br, bxt, bxr = m.groups()
        if row_ts == ts:
            continue
        history_rows.append(f"| `{row_ts}` | `{bt}` | `{br}` | `{bxt}` | `{bxr}` |")
    history_rows = history_rows[:10]
    if not history_rows:
        history_rows.append(f"| `{ts}` | `{bcc_tip}` | `{bcc_ok}` | `{bccx_tip}` | `{bccx_ok}` |")

    alerts = [
        "- **`BCC`:** "
        + (
            f"Desktop sweep verified {bcc_ok}/{bcc.get('probed_count', 0)} reachable peers at tip `{bcc_tip}`."
            if bcc_ok > 0
            else "NO_REACHABLE_PEERS: 0 clearnet peers responded during this sweep."
        ),
        "- **`BCCX`:** "
        + (
            f"Desktop sweep verified {bccx_ok}/{bccx.get('probed_count', 0)} reachable peers at tip `{bccx_tip}`."
            if bccx_ok > 0
            else "NO_REACHABLE_PEERS: 0 clearnet peers responded during this sweep."
        ),
    ]

    md = f"""# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor

![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-{bcc_ok}%20Reachable-{bcc_badge_color}?style=flat-square) ![BCC Tip](https://img.shields.io/badge/BCC%20Tip-{bcc_tip}-F7931A?style=flat-square) ![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-{bccx_ok}%20Reachable-{bccx_badge_color}?style=flat-square) ![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-{bccx_tip}-FF6B00?style=flat-square)

**Last Sweep (UTC):** `{ts}` *(generated on **Desktop**; GitHub-hosted `ubuntu-latest` CI is guarded as a no-op on `0/0` because runners lack IPv6 and `86.152.244.209` ports `9239`/`33089` time out on IPv4)*

> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.

---

## Dual-Chain Tip Consensus & Reachability Breakdown

| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |
| :--- | :--- | :--- |
| **Network Status** | `{bcc_status}` | `{bccx_status}` |
| **Consensus Chain Tip / Best Tip** | `{bcc_tip}` / `{bcc.get("best_height", 0)}` | `{bccx_tip}` / `{bccx.get("best_height", 0)}` |
| **Blocks Advanced (vs. Prior Sweep)** | `{bcc_delta}` | `{bccx_delta}` |
| **Reachable / Probed Nodes** | `{bcc_ok} / {bcc.get("probed_count", 0)}` | `{bccx_ok} / {bccx_ok_denom if (bccx_ok_denom := bccx.get("probed_count", 0)) is not None else 0}` |
| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `{bcc_t.get("ipv4_reachable", 0)}` / `{bcc_t.get("ipv6_reachable", 0)}` / `{bcc_t.get("onion_advertised", 0)}` | `{bccx_t.get("ipv4_reachable", 0)}` / `{bccx_t.get("ipv6_reachable", 0)}` / `{bccx_t.get("onion_advertised", 0)}` |
| **Protocol Versions** | {fmt_map(bcc.get("protocol_versions", {}))} | {fmt_map(bccx.get("protocol_versions", {}))} |
| **Observed Client User Agents** | {fmt_map(bcc.get("client_versions", {}))} | {fmt_map(bccx.get("client_versions", {}))} |
| **Public Opt-In Seed Nodes** | `{len(bcc.get("public_opt_in_peers", []))}` | `{len(bccx.get("public_opt_in_peers", []))}` |
| **Mainnet P2P Port / Magic** | `9239` / `32 5e 6f 86` | `33089` / `b8 08 72 09` |

### Active Consensus & Stall Alerts

{chr(10).join(alerts)}

### Transport Stage Summary (Aggregate, Zero Residential IP Retention)

- **BCC:** `{bcc_stage}`
- **BCCX:** `{bccx_stage}`

---

## Recent Telemetry Sweeps (Last 10 Runs)

| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |
| :--- | :--- | :--- | :--- | :--- |
{chr(10).join(history_rows)}

---

## Pro Telemetry & HASHLINE Static JSON Endpoints

- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`
- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`
"""
    STATUS_MD.write_text(md, encoding="utf-8", newline="\n")
    print(f"[+] Updated STATUS.md ({ts}) | BCC={bcc_ok}/{bcc.get('probed_count', 0)} BCCX={bccx_ok}/{bccx.get('probed_count', 0)}")


if __name__ == "__main__":
    main()
