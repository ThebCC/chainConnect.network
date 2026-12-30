#!/usr/bin/env python3
"""
chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor (v1.2)
Targets: Original BitconnectCoin (BCC) & BitconnectX (BCCX)

Evaluates:
- Chain tip consensus (modal height vs. best height) & split/stalled-tip alerts
- Protocol version distribution & user-agent breakdown
- Reachability transport breakdown (Clearnet IPv4 vs. IPv6 vs. Tor .onion)
- Relay/SDK probe fallback from network-status/connections.json
- Static JSON feed (network-status/health.json) + Markdown dashboard (STATUS.md)
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
PEERS_JSON_PATH = REPO_ROOT / "p2p-seed" / "peers.json"
CONNECTIONS_JSON_PATH = SCRIPT_DIR / "connections.json"
HEALTH_JSON_PATH = SCRIPT_DIR / "health.json"
STATUS_MD_PATH = REPO_ROOT / "STATUS.md"

MAX_HISTORY_ENTRIES = 30
SPLIT_THRESHOLD_BLOCKS = 6

CHAIN_META = {
    "BCC": {"name": "Original BitconnectCoin", "ticker": "BCC", "port": 9239, "magic": "32 5e 6f 86"},
    "BCCX": {"name": "BitconnectX", "ticker": "BCCX", "port": 33089, "magic": "b8 08 72 09"},
}


def load_existing_history() -> List[Dict[str, Any]]:
    if not HEALTH_JSON_PATH.exists():
        return []
    try:
        data = json.loads(HEALTH_JSON_PATH.read_text(encoding="utf-8"))
        history = data.get("history", [])
        return history if isinstance(history, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def load_connections_data() -> Dict[str, Any]:
    if not CONNECTIONS_JSON_PATH.exists():
        return {}
    try:
        raw = json.loads(CONNECTIONS_JSON_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def summarize_relay_probes(connections_raw: Dict[str, Any], ticker: str) -> Tuple[int, int]:
    entry = connections_raw.get(ticker) or connections_raw.get(ticker.lower()) or {}
    if not isinstance(entry, dict):
        return 0, 0

    probes = entry.get("probes") or []
    verified_probes = [
        p for p in probes
        if isinstance(p, dict)
        and p.get("tcp_ok") is True
        and p.get("magic_ok") is not False
        and p.get("checksum_ok") is not False
        and not p.get("error")
    ]
    verified_endpoints = entry.get("verified_endpoints") or []
    verified_count = max(len(verified_probes), len(verified_endpoints) if not probes else 0)

    probe_heights = [
        int(p.get("height") or 0)
        for p in verified_probes
        if int(p.get("height") or 0) > 0
    ]
    entry_best = int(entry.get("best_height") or 0)
    relay_best_height = max([entry_best, *probe_heights], default=0)
    return verified_count, relay_best_height


def load_connections_section(connections_raw: Dict[str, Any]) -> List[str]:
    if not connections_raw:
        return []

    lines = [
        "---",
        "",
        "## Live Relay & Seed Probe Printout",
        "",
        "| Chain | Port | Best Height | Verified Endpoints | Latency (ms) |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for ticker in ("BCC", "BCCX"):
        entry = connections_raw.get(ticker) or connections_raw.get(ticker.lower()) or {}
        probes = entry.get("probes") or []
        verified = ", ".join(f"`{ep}`" for ep in (entry.get("verified_endpoints") or [])) or "_none_"
        latencies = ", ".join(
            f"`{p['endpoint']}={p['latency_ms']}`"
            for p in probes
            if p.get("tcp_ok") and p.get("latency_ms") is not None
        ) or "_n/a_"
        lines.append(
            f"| `{ticker}` | `{entry.get('port', '')}` | `{int(entry.get('best_height') or 0):,}` | {verified} | {latencies} |"
        )
    lines.append("")
    return lines


def format_map(mapping: Dict[str, Any], prefix: str = "") -> str:
    if not mapping:
        return "_None reported_"
    items = sorted(mapping.items(), key=lambda x: (-int(x[1]), x[0]))
    return ", ".join(f"`{prefix}{k}` ({v})" for k, v in items)


def block_timing(ticker: str, generated_at: str) -> Dict[str, Any]:
    """Age of the newest block, and this chain's own recent gaps to judge it by."""
    path = REPO_ROOT / "block-explorer" / "data" / f"headers-{ticker.lower()}.jsonl"
    summary_path = REPO_ROOT / "block-explorer" / "data" / "summary.json"
    try:
        chain = json.loads(summary_path.read_text(encoding="utf-8"))["chains"][ticker]
        if not chain.get("synced"):
            return {}
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        times = [_epoch(r["timestamp_utc"]) for r in rows]
        now = _epoch(generated_at)
    except (OSError, KeyError, TypeError, ValueError):
        return {}
    gaps = sorted(b - a for a, b in zip(times, times[1:]))
    if len(gaps) < 100:
        return {}
    return {
        "last_block_time_utc": rows[-1]["timestamp_utc"],
        "last_block_age_seconds": max(0, int(now - times[-1])),
        "quiet_after_seconds": int(gaps[int(0.99 * (len(gaps) - 1))]),
        "stalled_after_seconds": int(gaps[-1]),
    }


def _epoch(stamp: str) -> float:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()


def evaluate_alerts(
    reachable: int,
    relay_verified_count: int,
    consensus_height: int,
    best_height: int,
    height_dist: Dict[str, Any],
    timing: Dict[str, Any],
) -> List[str]:
    alerts: List[str] = []
    if reachable == 0:
        if relay_verified_count > 0:
            alerts.append(
                f"CRAWLER_EMPTY_RELAY_OK: 0 clearnet crawler peers responded, but {relay_verified_count} relay probe(s) verified."
            )
        else:
            alerts.append("NO_REACHABLE_PEERS: 0 clearnet peers responded during this sweep.")
        return alerts

    if best_height > 0 and consensus_height > 0 and (best_height - consensus_height) >= SPLIT_THRESHOLD_BLOCKS:
        alerts.append(
            f"TIP_DIVERGENCE: Highest observed tip ({best_height:,}) leads modal consensus ({consensus_height:,}) by {best_height - consensus_height:,} blocks."
        )

    if len(height_dist) >= 2 and reachable >= 2:
        counts = sorted((int(v) for v in height_dist.values()), reverse=True)
        minority_share = sum(counts[1:]) / max(1, sum(counts))
        if minority_share >= 0.25:
            alerts.append(
                f"CHAIN_SPLIT_WARNING: {round(minority_share * 100)}% of reachable nodes report a non-consensus block height."
            )

    if timing and timing["last_block_age_seconds"] > timing["stalled_after_seconds"]:
        alerts.append(
            f"STALLED_TIP_NOTICE: No new block for {timing['last_block_age_seconds'] / 3600:.1f} hours, "
            "longer than any gap in the recent blocks."
        )

    return alerts


def find_prior_history_entry(history: List[Dict[str, Any]], generated_at: str) -> Dict[str, Any]:
    for entry in reversed(history):
        if isinstance(entry, dict) and entry.get("timestamp_utc") != generated_at:
            return entry
    return {}


def main() -> None:
    if not PEERS_JSON_PATH.exists():
        raise FileNotFoundError(f"Missing {PEERS_JSON_PATH}; run p2p-seed/crawler.py first.")

    peers_data = json.loads(PEERS_JSON_PATH.read_text(encoding="utf-8"))
    generated_at = peers_data.get("generated_at_utc") or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    chains_raw = peers_data.get("chains", {})
    connections_raw = load_connections_data()

    history = load_existing_history()
    prev_entry = find_prior_history_entry(history, generated_at)
    prev_chains = prev_entry.get("chains", {}) if isinstance(prev_entry, dict) else {}

    chains_health: Dict[str, Dict[str, Any]] = {}
    history_chains: Dict[str, Dict[str, Any]] = {}

    for ticker, meta in CHAIN_META.items():
        c = chains_raw.get(ticker, {})
        probed = int(c.get("probed_count", 0))
        reachable = int(c.get("reachable_count", 0))
        crawler_consensus = int(c.get("consensus_height", 0))
        crawler_best = int(c.get("best_height", crawler_consensus))
        height_dist = c.get("height_distribution", {}) or {}
        proto_versions = c.get("protocol_versions", {}) or {}
        client_versions = c.get("client_versions", {}) or {}
        opt_in_peers = c.get("public_opt_in_peers", []) or []

        relay_verified_count, relay_best_height = summarize_relay_probes(connections_raw, ticker)

        consensus_height = crawler_consensus
        best_height = crawler_best
        if reachable == 0 and relay_verified_count > 0 and relay_best_height > 0:
            consensus_height = relay_best_height
            best_height = max(best_height, relay_best_height)

        raw_transport = c.get("transport_breakdown", {}) or {}
        transport = {
            "ipv4_reachable": int(raw_transport.get("ipv4_reachable", reachable)),
            "ipv6_reachable": int(raw_transport.get("ipv6_reachable", 0)),
            "onion_advertised": int(raw_transport.get("onion_advertised", 0)),
        }

        prev_c = prev_chains.get(ticker, {}) if isinstance(prev_chains, dict) else {}
        prev_tip = int(prev_c.get("consensus_height", 0))
        block_delta = (
            (consensus_height - prev_tip)
            if (consensus_height > 0 and prev_tip > 0 and consensus_height >= prev_tip)
            else 0
        )

        timing = block_timing(ticker, generated_at)
        alerts = evaluate_alerts(
            reachable=reachable,
            relay_verified_count=relay_verified_count,
            consensus_height=consensus_height,
            best_height=best_height,
            height_dist=height_dist,
            timing=timing,
        )

        non_stall_alerts = [a for a in alerts if not a.startswith("STALLED_TIP_NOTICE:")]

        if reachable >= 1 and len(non_stall_alerts) < len(alerts):
            state, badge_color, label = "STALLED", "red", "Stalled"
        elif reachable >= 2 and consensus_height > 0 and not non_stall_alerts:
            state, badge_color, label = "ONLINE", "brightgreen", "Online"
        elif reachable >= 1 and consensus_height > 0:
            state, badge_color, label = "DEGRADED", "yellow", "Degraded"
        elif reachable == 0 and relay_verified_count > 0:
            state, badge_color, label = "RELAY_ONLY", "orange", "Relay%20Only"
        elif reachable > 0:
            state, badge_color, label = "HANDSHAKE_ONLY", "orange", "Handshake%20Only"
        else:
            state, badge_color, label = "UNREACHABLE", "lightgrey", "0%20Reachable"

        chains_health[ticker] = {
            "name": meta["name"],
            "ticker": ticker,
            "port": meta["port"],
            "magic": meta["magic"],
            "status": state,
            "badge_label": label,
            "badge_color": badge_color,
            "probed_count": probed,
            "reachable_count": reachable,
            "relay_verified_count": relay_verified_count,
            "relay_best_height": relay_best_height,
            "consensus_height": consensus_height,
            "best_height": best_height,
            "blocks_since_last_sweep": block_delta,
            "height_distribution": height_dist,
            "transport_breakdown": transport,
            "protocol_versions": proto_versions,
            "client_versions": client_versions,
            "public_opt_in_count": len(opt_in_peers),
            "alerts": alerts,
            **timing,
        }

        history_chains[ticker] = {
            "reachable_count": reachable,
            "relay_verified_count": relay_verified_count,
            "consensus_height": consensus_height,
            "blocks_delta": block_delta,
            "alert_count": len(alerts),
        }

    if not history or history[-1].get("timestamp_utc") != generated_at:
        history.append({"timestamp_utc": generated_at, "chains": history_chains})
    else:
        history[-1]["chains"] = history_chains

    history = history[-MAX_HISTORY_ENTRIES:]

    health_doc = {
        "service": "chainConnect.network",
        "module": "network-status",
        "version": "1.2.0",
        "privacy_policy": "Zero non-opt-in IP retention. Tracks chain-tip consensus, transport counts, and protocol versions only.",
        "feeds": {
            "peers_json": "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json",
            "health_json": "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json",
            "connections_json": "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json",
        },
        "updated_at_utc": generated_at,
        "chains": chains_health,
        "history": history,
    }

    HEALTH_JSON_PATH.write_text(json.dumps(health_doc, indent=2) + "\n", encoding="utf-8", newline="\n")

    bcc = chains_health["BCC"]
    bccx = chains_health["BCCX"]

    md_lines = [
        "# chainConnect.network - Live Network Health & Chain-Tip Consensus Monitor",
        "",
        f"![BCC Status](https://img.shields.io/badge/BCC%20Mainnet-{bcc['badge_label']}-{bcc['badge_color']}?style=flat-square) "
        f"![BCC Tip](https://img.shields.io/badge/BCC%20Tip-{bcc['consensus_height']}-F7931A?style=flat-square) "
        f"![BCCX Status](https://img.shields.io/badge/BCCX%20Mainnet-{bccx['badge_label']}-{bccx['badge_color']}?style=flat-square) "
        f"![BCCX Tip](https://img.shields.io/badge/BCCX%20Tip-{bccx['consensus_height']}-FF6B00?style=flat-square)",
        "",
        f"**Last Automated Sweep (UTC):** `{generated_at}` *(runs every 6 hours via GitHub Actions)*",
        "",
        "> **Privacy Guarantee:** Tracks non-identifying network vitals only (chain-tip consensus, IPv4/IPv6/Tor transport counts, and protocol versions). Zero residential IP addresses are ever logged or published.",
        "",
        "---",
        "",
        "## Dual-Chain Tip Consensus & Reachability Breakdown",
        "",
        "| Metric | Original BitconnectCoin (`BCC`) | BitconnectX (`BCCX`) |",
        "| :--- | :--- | :--- |",
        f"| **Network Status** | `{bcc['status']}` | `{bccx['status']}` |",
        f"| **Consensus Chain Tip / Best Tip** | `{bcc['consensus_height']:,}` / `{bcc['best_height']:,}` | `{bccx['consensus_height']:,}` / `{bccx['best_height']:,}` |",
        f"| **Blocks Advanced (vs. Prior Sweep)** | `+{bcc['blocks_since_last_sweep']:,}` | `+{bccx['blocks_since_last_sweep']:,}` |",
        f"| **Reachable / Probed Nodes** | `{bcc['reachable_count']} / {bcc['probed_count']}` | `{bccx['reachable_count']} / {bccx['probed_count']}` |",
        f"| **Verified Relay Probes** | `{bcc['relay_verified_count']}` | `{bccx['relay_verified_count']}` |",
        f"| **Transport Breakdown (IPv4 / IPv6 / .onion)** | `{bcc['transport_breakdown']['ipv4_reachable']}` / `{bcc['transport_breakdown']['ipv6_reachable']}` / `{bcc['transport_breakdown']['onion_advertised']}` | `{bccx['transport_breakdown']['ipv4_reachable']}` / `{bccx['transport_breakdown']['ipv6_reachable']}` / `{bccx['transport_breakdown']['onion_advertised']}` |",
        f"| **Protocol Versions** | {format_map(bcc['protocol_versions'], 'v')} | {format_map(bccx['protocol_versions'], 'v')} |",
        f"| **Observed Client User Agents** | {format_map(bcc['client_versions'])} | {format_map(bccx['client_versions'])} |",
        f"| **Public Opt-In Seed Nodes** | `{bcc['public_opt_in_count']}` | `{bccx['public_opt_in_count']}` |",
        f"| **Mainnet P2P Port / Magic** | `{bcc['port']}` / `{bcc['magic']}` | `{bccx['port']}` / `{bccx['magic']}` |",
        "",
        "### Active Consensus & Stall Alerts",
        "",
    ]

    for ticker in ("BCC", "BCCX"):
        c_alerts = chains_health[ticker]["alerts"]
        if c_alerts:
            for a in c_alerts:
                md_lines.append(f"- **`{ticker}`:** {a}")
        else:
            md_lines.append(f"- **`{ticker}`:** No chain splits or stalled-tip alerts detected.")

    md_lines.append("")
    md_lines.extend(load_connections_section(connections_raw))

    md_lines.extend([
        "---",
        "",
        "## Recent Telemetry Sweeps (Last 10 Runs)",
        "",
        "| Sweep Timestamp (UTC) | BCC Chain Tip | BCC Reachable | BCCX Chain Tip | BCCX Reachable |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ])

    for entry in reversed(history[-10:]):
        ts = entry.get("timestamp_utc", "unknown")
        ec = entry.get("chains", {})
        ebcc = ec.get("BCC", {})
        ebccx = ec.get("BCCX", {})
        md_lines.append(
            f"| `{ts}` | `{int(ebcc.get('consensus_height', 0)):,}` | `{int(ebcc.get('reachable_count', 0))}` "
            f"| `{int(ebccx.get('consensus_height', 0)):,}` | `{int(ebccx.get('reachable_count', 0))}` |"
        )

    md_lines.extend([
        "",
        "---",
        "",
        "## Pro Telemetry & HASHLINE Static JSON Endpoints",
        "",
        "- **Dual-Chain Peer & Consensus Manifest:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json`",
        "- **Network Health & Rolling History Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json`",
        "- **Live Relay & Seed Probe Feed:** `https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/connections.json`",
        "",
    ])

    STATUS_MD_PATH.write_text("\n".join(md_lines), encoding="utf-8", newline="\n")
    print(f"[+] Rendered STATUS.md & network-status/health.json (BCC tip={bcc['consensus_height']}, BCCX tip={bccx['consensus_height']})")


if __name__ == "__main__":
    main()
