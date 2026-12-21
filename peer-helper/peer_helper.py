#!/usr/bin/env python3
"""
chainConnect.network - Dual-Chain Capsule Workbench & Peer Helper
Trust-minimized, zero-wallet, zero-RPC, zero-telemetry P2P & PoS observation workbench
for BitConnect (BCC) and BitConnectX (BCCX).

Guardrails:
  - Zero wallets, zero RPC, zero telemetry, zero auto-writes by default.
  - Tier 0 stays zero-socket, RAM-only default.
  - Read-only ("rb") blk*.dat tail & continuity forensics (zero writes).
  - Tier 1+ socket probes are strictly opt-in with configurable patient timeouts.
  - Honest assurance boundaries: wire proofs verify P2P reachability, magic bytes,
    checksums, clock skew, RTT, inv/addr gossip, and SPV-style header math—never
    full-node UTXO, script, or PoS kernel consensus validity.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import io
import ipaddress
import json
import math
import platform
import socket
import statistics
import struct
import sys
import threading
import time
import tkinter as tk
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk

APP_TITLE = "chainConnect.network - Dual-Chain Capsule & Peer Helper"
SEED_HOST = "chainconnect.network"
ICON_PNG_NAME = "chainconnect.png"
ICON_ICO_NAME = "chainconnect.ico"

DEFAULT_CONNECT_TIMEOUT = 10.0
DEFAULT_VERSION_TIMEOUT = 8.0
DEFAULT_GOSSIP_TIMEOUT = 8.0
DEFAULT_HOP_CAP = 4

DEFAULT_CHAINS = {
    "BCC": {
        "label": "BitConnect (BCC)",
        "port": 9239,
        "magic": "325e6f86",
        "protocol_version": 60013,
        "conf": "bitconnect.conf",
        "consensus_model": "Hybrid PoW/PoS legacy fork (historical reference)",
    },
    "BCCX": {
        "label": "BitConnectX (BCCX)",
        "port": 33089,
        "magic": "b8087209",
        "protocol_version": 60013,
        "conf": "bitconnectx.conf",
        "consensus_model": "Dual-chain P2P observer target (historical reference)",
    },
}

CHAINS: dict[str, dict] = {k: dict(v) for k, v in DEFAULT_CHAINS.items()}

PROOF_MATRIX = [
    {
        "claim": "DNS dual-stack resolution",
        "method": "socket.getaddrinfo()",
        "tier": "Tier 1+",
        "proves": "Hostname maps to A/AAAA records.",
        "does_not_prove": "Record ownership, BGP route stability, or uptime history.",
    },
    {
        "claim": "Multi-vantage quorum comparison",
        "method": "Independent seed/peer list in RAM",
        "tier": "Tier 1+",
        "proves": "Whether multiple vantages agree on height, magic, agent, and services.",
        "does_not_prove": "Absence of sybil peers if all supplied vantages share one operator.",
    },
    {
        "claim": "Magic & double-SHA256 framing",
        "method": "24-byte header + sha256d(payload)[:4]",
        "tier": "Tier 1/2",
        "proves": "Peer speaks chain-framed P2P messages with intact checksums.",
        "does_not_prove": "Source-code authenticity or absence of modified consensus rules.",
    },
    {
        "claim": "Version handshake, height & clock skew",
        "method": "version/verack + ping/pong",
        "tier": "Tier 1/2",
        "proves": "Advertised protocol version, user agent, height, services, and skew.",
        "does_not_prove": "That advertised height is unforgeable without full header/block validation.",
    },
    {
        "claim": "Peer gossip, inv & eclipse telemetry",
        "method": "getaddr -> addr / inv + prefix/ts clustering",
        "tier": "Tier 2",
        "proves": "Peer shares address/inventory records, prefix spread, and timestamp skew.",
        "does_not_prove": "That gossiped peers are sybil-free or currently synced.",
    },
    {
        "claim": "Raw 80-byte header-chain SPV check",
        "method": "hashPrevBlock link + nbits target + MTP",
        "tier": "Tier 0",
        "proves": "Header linkage, double-SHA256 target check, and median-time-past ordering.",
        "does_not_prove": "Full UTXO/script validity or PoS kernel/stake soundness.",
    },
    {
        "claim": "Local block/header continuity",
        "method": "Read-only ('rb') blk*.dat scan",
        "tier": "Tier 0",
        "proves": "On-disk magic framing, prev_hash links, and non-regressing timestamps.",
        "does_not_prove": "Full UTXO/script validity or PoS kernel/stake soundness.",
    },
]

POS_RESEARCH_NOTES = {
    "gini_coefficient": "Measures inequality of block sizes/weights in [0, 1]; 0 = uniform, higher = concentrated.",
    "hhi_concentration": "Herfindahl-Hirschman Index (sum of shares^2 in [0, 1]); > 0.25 indicates high staker concentration.",
    "shannon_entropy_bits": "Diversity of observed staker fingerprints in bits; higher = broader distribution across window.",
    "flurry_streak": "Consecutive blocks with dt_sec <= 20s; useful for inspecting timestamp/PoS burstiness vs. steady cadence.",
    "clock_skew_sec": "peer_timestamp - local_utc_now; large drift can cause peers to reject blocks or stall sync.",
    "mtp_rule": "Median-Time-Past requires a block timestamp to exceed the median of the previous 11 blocks (where applicable).",
}

ONBOARDING_CHECKLIST = [
    "1. Verify NTP system clock sync (peer timestamps and clock skew checks depend on accurate UTC).",
    "2. Confirm firewall & IPv6/IPv4 routing readiness before switching from listen=0 to listen=1.",
    "3. Keep server=0 and omit rpcuser=/rpcpassword= for read-only observer nodes.",
    "4. Compare outputs across at least 2 independent seeds/peers (multi-vantage quorum).",
    "5. Independently verify daemon source code, build checksums, and signatures before running a full node.",
]

SAMPLE_CAPSULE = {
    "service": "chainConnect.network",
    "mode": "capsule_sample",
    "generated_at_utc": "2026-12-19T02:17:05Z",
    "chains": {
        "BCC": {
            "port": 9239,
            "magic": "325e6f86",
            "consensus_height": 2429490,
            "peers": [],
            "replay_blocks": [
                {"height": 2429481, "dt_sec": 62, "size_bytes": 2110, "nbits": "1b04a210", "leading_zero_bits": 36, "staker_fp": "11c7a0"},
                {"height": 2429482, "dt_sec": 14, "size_bytes": 980,  "nbits": "1b04a210", "leading_zero_bits": 34, "staker_fp": "7c02b1"},
                {"height": 2429483, "dt_sec": 11, "size_bytes": 1050, "nbits": "1b04a210", "leading_zero_bits": 35, "staker_fp": "7c02b1"},
                {"height": 2429484, "dt_sec": 59, "size_bytes": 2480, "nbits": "1b04a210", "leading_zero_bits": 37, "staker_fp": "3f108e"},
                {"height": 2429485, "dt_sec": 64, "size_bytes": 1990, "nbits": "1b04a210", "leading_zero_bits": 35, "staker_fp": "9a41c2"},
                {"height": 2429486, "dt_sec": 57, "size_bytes": 2320, "nbits": "1b04a210", "leading_zero_bits": 38, "staker_fp": "5d4409"},
                {"height": 2429487, "dt_sec": 66, "size_bytes": 2740, "nbits": "1b04a210", "leading_zero_bits": 36, "staker_fp": "e19d04"},
                {"height": 2429488, "dt_sec": 52, "size_bytes": 1860, "nbits": "1b04a210", "leading_zero_bits": 37, "staker_fp": "22a8f7"},
                {"height": 2429489, "dt_sec": 61, "size_bytes": 2210, "nbits": "1b04a210", "leading_zero_bits": 36, "staker_fp": "8b3e11"},
                {"height": 2429490, "dt_sec": 60, "size_bytes": 2405, "nbits": "1b04a210", "leading_zero_bits": 39, "staker_fp": "11c7a0"},
            ],
        },
        "BCCX": {
            "port": 33089,
            "magic": "b8087209",
            "consensus_height": 655621,
            "peers": [],
            "replay_blocks": [
                {"height": 655616, "dt_sec": 68, "size_bytes": 820,  "nbits": "1c00ffff", "leading_zero_bits": 32, "staker_fp": "4a019c"},
                {"height": 655617, "dt_sec": 63, "size_bytes": 910,  "nbits": "1c00ffff", "leading_zero_bits": 33, "staker_fp": "6e2b40"},
                {"height": 655618, "dt_sec": 17, "size_bytes": 640,  "nbits": "1c00ffff", "leading_zero_bits": 32, "staker_fp": "4a019c"},
                {"height": 655619, "dt_sec": 58, "size_bytes": 1040, "nbits": "1c00ffff", "leading_zero_bits": 34, "staker_fp": "91f03a"},
                {"height": 655620, "dt_sec": 61, "size_bytes": 980,  "nbits": "1c00ffff", "leading_zero_bits": 33, "staker_fp": "c38d12"},
                {"height": 655621, "dt_sec": 64, "size_bytes": 995,  "nbits": "1c00ffff", "leading_zero_bits": 35, "staker_fp": "4a019c"},
            ],
        },
    },
}

INV_TYPES = {0: "ERROR", 1: "MSG_TX", 2: "MSG_BLOCK", 3: "MSG_FILTERED_BLOCK"}


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def _resource_path(filename: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    cand = base / filename
    if cand.exists():
        return cand
    return Path.cwd() / filename


def _apply_window_icon(root: tk.Tk) -> dict:
    png_path = _resource_path(ICON_PNG_NAME)
    ico_path = _resource_path(ICON_ICO_NAME)
    try:
        if platform.system() == "Windows" and ico_path.exists():
            root.iconbitmap(default=str(ico_path))
            return {"icon_applied": True, "source": str(ico_path)}
    except Exception:
        pass
    try:
        if png_path.exists():
            img = tk.PhotoImage(file=str(png_path))
            root.iconphoto(True, img)
            root._icon_img = img
            return {"icon_applied": True, "source": str(png_path)}
    except Exception:
        pass
    return {"icon_applied": False, "source": None}


def _double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def _encode_varstr(s: str) -> bytes:
    raw = s.encode("utf-8")
    if len(raw) < 253:
        return bytes([len(raw)]) + raw
    return b"\xfd" + struct.pack("<H", len(raw)) + raw


def _read_compact_size(buf: bytes, offset: int = 0) -> tuple[int | None, int]:
    if offset >= len(buf):
        return None, offset
    first = buf[offset]
    if first < 253:
        return first, offset + 1
    if first == 0xFD and offset + 3 <= len(buf):
        return struct.unpack("<H", buf[offset + 1 : offset + 3])[0], offset + 3
    if first == 0xFE and offset + 5 <= len(buf):
        return struct.unpack("<I", buf[offset + 1 : offset + 5])[0], offset + 5
    if first == 0xFF and offset + 9 <= len(buf):
        return struct.unpack("<Q", buf[offset + 1 : offset + 9])[0], offset + 9
    return None, offset


def _p2p_msg(magic_hex: str, cmd: str, payload: bytes) -> bytes:
    magic = bytes.fromhex(magic_hex)
    checksum = _double_sha256(payload)[:4]
    return magic + cmd.encode("ascii").ljust(12, b"\x00") + struct.pack("<I", len(payload)) + checksum + payload


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray()
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def _service_flags_desc(services: int | None) -> list[str]:
    if services is None:
        return []
    flags = []
    if services & 1:
        flags.append("NODE_NETWORK")
    if services & 2:
        flags.append("NODE_GETUTXO")
    if services & 4:
        flags.append("NODE_BLOOM")
    if services & 8:
        flags.append("NODE_WITNESS")
    return flags


def _classify_ip(ip_str: str) -> str:
    try:
        addr = ipaddress.ip_address(ip_str)
    except ValueError:
        return "invalid"
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if addr.is_loopback or addr.is_private or addr.is_link_local or addr.is_multicast or addr.is_unspecified or addr.is_reserved:
        return "non_routable"
    return "routable_v6" if isinstance(addr, ipaddress.IPv6Address) else "routable_v4"


def _ip_prefix(ip_str: str) -> str:
    try:
        addr = ipaddress.ip_address(ip_str)
        if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
            addr = addr.ipv4_mapped
        if isinstance(addr, ipaddress.IPv4Address):
            return str(ipaddress.ip_network(f"{addr}/24", strict=False))
        return str(ipaddress.ip_network(f"{addr}/48", strict=False))
    except ValueError:
        return "invalid"


def _subnet_concentration(peers: list[dict]) -> dict:
    buckets: dict[str, int] = {}
    for p in peers:
        if not str(p.get("kind", "")).startswith("routable"):
            continue
        pref = _ip_prefix(p["ip"])
        buckets[pref] = buckets.get(pref, 0) + 1
    total = sum(buckets.values())
    if total == 0:
        return {"total_routable": 0, "unique_prefixes": 0, "top_prefix": None, "top_share": 0.0, "clustered_warning": False}
    top_pref, top_cnt = max(buckets.items(), key=lambda kv: kv[1])
    share = round(top_cnt / total, 3)
    return {
        "total_routable": total,
        "unique_prefixes": len(buckets),
        "top_prefix": top_pref,
        "top_share": share,
        "clustered_warning": total >= 4 and share >= 0.75,
    }


def _eclipse_telemetry(peers: list[dict]) -> dict:
    sc = _subnet_concentration(peers)
    ts_vals = sorted(int(p["ts"]) for p in peers if isinstance(p.get("ts"), int) and p["ts"] > 0)
    narrow_ts_cluster = False
    ts_span_sec = None
    if len(ts_vals) >= 3:
        ts_span_sec = ts_vals[-1] - ts_vals[0]
        narrow_ts_cluster = ts_span_sec <= 300
    risk_flags = []
    if sc["clustered_warning"]:
        risk_flags.append("prefix_concentration")
    if narrow_ts_cluster:
        risk_flags.append("narrow_timestamp_cluster")
    if sc["total_routable"] == 1:
        risk_flags.append("single_routable_peer")
    return {
        "prefix_buckets": sc,
        "timestamp_samples": len(ts_vals),
        "timestamp_span_sec": ts_span_sec,
        "narrow_timestamp_cluster": narrow_ts_cluster,
        "eclipse_risk_flags": risk_flags,
        "eclipse_suspect": "prefix_concentration" in risk_flags and narrow_ts_cluster,
    }


def _parse_addr_entries(gbody: bytes) -> dict:
    count, off = _read_compact_size(gbody, 0)
    if count is None:
        return {"count": 0, "ipv4": 0, "ipv6": 0, "routable": 0, "non_routable": 0, "peers": [], "parse": "none"}
    entry_size = 30
    avail = max(0, (len(gbody) - off) // entry_size)
    v4 = v6 = routable = non_routable = 0
    peers = []
    pos = off
    for _ in range(min(int(count), avail)):
        ts = struct.unpack("<I", gbody[pos : pos + 4])[0]
        svc = struct.unpack("<Q", gbody[pos + 4 : pos + 12])[0]
        ip_raw = gbody[pos + 12 : pos + 28]
        port = struct.unpack(">H", gbody[pos + 28 : pos + 30])[0]
        if ip_raw.startswith(b"\x00" * 10 + b"\xff\xff"):
            ip_str = socket.inet_ntoa(ip_raw[12:16])
            v4 += 1
        else:
            ip_str = socket.inet_ntop(socket.AF_INET6, ip_raw)
            v6 += 1
        kind = _classify_ip(ip_str)
        if kind.startswith("routable"):
            routable += 1
        else:
            non_routable += 1
        peers.append({"ip": ip_str, "port": port, "services": svc, "ts": ts, "kind": kind})
        pos += entry_size
    return {
        "count": int(count),
        "parsed": avail,
        "ipv4": v4,
        "ipv6": v6,
        "routable": routable,
        "non_routable": non_routable,
        "peers": peers,
        "parse": "exact" if avail >= int(count) else "partial",
    }


def _parse_inv_entries(gbody: bytes) -> dict:
    count, off = _read_compact_size(gbody, 0)
    if count is None:
        return {"count": 0, "tx": 0, "block": 0, "other": 0, "items": []}
    avail = max(0, (len(gbody) - off) // 36)
    tx = block = other = 0
    items = []
    pos = off
    for _ in range(min(int(count), avail)):
        itype = struct.unpack("<I", gbody[pos : pos + 4])[0]
        ihash = gbody[pos + 4 : pos + 36][::-1].hex()
        if itype == 1:
            tx += 1
        elif itype == 2:
            block += 1
        else:
            other += 1
        items.append({"type": INV_TYPES.get(itype, f"UNKNOWN_{itype}"), "hash": ihash})
        pos += 36
    return {"count": int(count), "tx": tx, "block": block, "other": other, "items": items[:12]}


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    idx = (len(s) - 1) * pct
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(s[lo], 1)
    return round(s[lo] + (s[hi] - s[lo]) * (idx - lo), 1)


def _redact_ip(ip_str: str) -> str:
    if ":" in ip_str:
        parts = [p for p in ip_str.split(":") if p]
        head = ":".join(parts[:2]) if parts else "ipv6"
        return f"{head}::[redacted]"
    parts = ip_str.split(".")
    return f"{parts[0]}.{parts[1]}.x.x" if len(parts) == 4 else "[redacted]"


def export_chain_registry_json(chains_obj: dict | None = None) -> str:
    obj = chains_obj or CHAINS
    canonical = json.dumps(obj, sort_keys=True).encode("utf-8")
    payload = {
        "schema": "chainconnect.chain_registry",
        "registry_sha256": hashlib.sha256(canonical).hexdigest(),
        "chains": obj,
    }
    return json.dumps(payload, indent=2)


def load_chain_registry_json(raw_text: str, pinned_sha256: str | None = None) -> dict:
    trimmed = raw_text.lstrip("\ufeff").strip()
    parsed = json.loads(trimmed)
    chains_data = parsed.get("chains") if isinstance(parsed, dict) and isinstance(parsed.get("chains"), dict) else parsed
    if not isinstance(chains_data, dict) or not chains_data:
        return {"ok": False, "error": "Invalid chain registry JSON."}
    canonical = json.dumps(chains_data, sort_keys=True).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    if pinned_sha256 and digest.lower() != pinned_sha256.strip().lower():
        return {"ok": False, "error": "Pinned registry SHA-256 mismatch.", "digest": digest}
    validated = {}
    for k, cfg in chains_data.items():
        if not isinstance(cfg, dict):
            continue
        port = int(cfg["port"])
        magic = str(cfg["magic"]).lower().strip()
        bytes.fromhex(magic)
        if len(magic) != 8:
            return {"ok": False, "error": f"Invalid magic length for {k}"}
        validated[str(k)] = {
            "label": str(cfg.get("label", k)),
            "port": port,
            "magic": magic,
            "protocol_version": int(cfg.get("protocol_version", 60013)),
            "conf": str(cfg.get("conf", f"{str(k).lower()}.conf")),
            "consensus_model": str(cfg.get("consensus_model", "Custom chain-spec")),
        }
    CHAINS.clear()
    CHAINS.update(validated)
    return {"ok": True, "chains_loaded": sorted(CHAINS.keys()), "registry_sha256": digest}


def verify_capsule_ed25519(capsule_text: str, public_key_b64_or_pem: str, signature_b64: str) -> dict:
    trimmed = capsule_text.lstrip("\ufeff").strip().encode("utf-8")
    digest = hashlib.sha256(trimmed).hexdigest()
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except Exception:
        return {
            "ok": False,
            "scheme": "ed25519",
            "capsule_sha256": digest,
            "error": "Optional dependency 'cryptography' not installed in this build; HMAC verification remains available.",
        }
    try:
        raw_sig = base64.b64decode(signature_b64.strip(), validate=True)
        pk_text = public_key_b64_or_pem.strip()
        if "BEGIN PUBLIC KEY" in pk_text:
            pub = serialization.load_pem_public_key(pk_text.encode("utf-8"))
        else:
            pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(pk_text, validate=True))
        if not isinstance(pub, Ed25519PublicKey):
            return {"ok": False, "scheme": "ed25519", "error": "Key is not Ed25519."}
        pub.verify(raw_sig, trimmed)
        return {"ok": True, "scheme": "ed25519", "capsule_sha256": digest}
    except Exception as exc:
        return {"ok": False, "scheme": "ed25519", "capsule_sha256": digest, "error": str(exc)}


def sign_capsule_hmac(capsule_text: str, secret_key: str) -> dict:
    ver = verify_capsule_json(capsule_text)
    if ver.get("verdict") != "PASS":
        return {"ok": False, "error": f"Capsule not valid: {ver.get('verdict')}"}
    trimmed = capsule_text.lstrip("\ufeff").strip().encode("utf-8")
    sig = hmac.new(secret_key.encode("utf-8"), trimmed, hashlib.sha256).hexdigest()
    return {
        "ok": True,
        "scheme": "hmac-sha256",
        "capsule_sha256": ver["sha256"],
        "signature": sig,
        "signed_at_utc": utc_now(),
        "note": "HMAC proves shared-secret integrity; use Ed25519 for public asymmetric verification.",
    }


def verify_capsule_hmac(capsule_text: str, secret_key: str, expected_sig: str) -> dict:
    trimmed = capsule_text.lstrip("\ufeff").strip().encode("utf-8")
    calc = hmac.new(secret_key.encode("utf-8"), trimmed, hashlib.sha256).hexdigest()
    return {"ok": hmac.compare_digest(calc.lower(), expected_sig.strip().lower()), "scheme": "hmac-sha256", "calc": calc}


def _nbits_to_target(nbits_int: int) -> int:
    exp = nbits_int >> 24
    mant = nbits_int & 0x007FFFFF
    if exp <= 3:
        return mant >> (8 * (3 - exp))
    return mant << (8 * (exp - 3))


def _nbits_to_target_hex(nbits_hex: str) -> dict:
    try:
        bits = int(nbits_hex, 16)
    except (ValueError, TypeError):
        return {"ok": False, "error": "invalid nbits"}
    exp = bits >> 24
    mant = bits & 0x007FFFFF
    target = _nbits_to_target(bits)
    max_target = 0x00FFFF * (1 << (8 * (0x1D - 3)))
    approx_diff = round(max_target / target, 4) if target > 0 else None
    return {
        "ok": True,
        "nbits": nbits_hex.lower(),
        "exp": exp,
        "mantissa": hex(mant),
        "target_bits": target.bit_length(),
        "approx_diff_vs_1d": approx_diff,
    }


def verify_headers_spv_hex(hex_blob: str) -> dict:
    cleaned = "".join(ch for ch in hex_blob if ch in "0123456789abcdefABCDEF")
    if not cleaned or len(cleaned) % 160 != 0:
        return {"ok": False, "error": "Header hex must be a non-empty multiple of 160 hex chars (80 bytes/header)."}
    raw = bytes.fromhex(cleaned)
    count = len(raw) // 80
    prev_hash_expected = None
    timestamps: list[int] = []
    linked = broken_links = pow_ok = pow_fail = mtp_ok = mtp_fail = 0
    summaries = []

    for i in range(count):
        hdr = raw[i * 80 : (i + 1) * 80]
        ver = struct.unpack("<i", hdr[0:4])[0]
        prev_hash = hdr[4:36][::-1].hex()
        ts = struct.unpack("<I", hdr[68:72])[0]
        nbits = struct.unpack("<I", hdr[72:76])[0]
        nonce = struct.unpack("<I", hdr[76:80])[0]
        h_bytes = _double_sha256(hdr)[::-1]
        h_hex = h_bytes.hex()
        h_int = int.from_bytes(h_bytes, "big")
        target = _nbits_to_target(nbits)

        link_state = "genesis_or_start"
        if prev_hash_expected is not None:
            if prev_hash == prev_hash_expected:
                linked += 1
                link_state = "linked"
            else:
                broken_links += 1
                link_state = "broken"

        meets_target = (target > 0 and h_int <= target)
        if meets_target:
            pow_ok += 1
        else:
            pow_fail += 1

        mtp_state = "start"
        if timestamps:
            mtp = statistics.median_low(timestamps[-11:])
            if ts > mtp:
                mtp_ok += 1
                mtp_state = "pass"
            else:
                mtp_fail += 1
                mtp_state = "fail"
        timestamps.append(ts)
        prev_hash_expected = h_hex

        summaries.append({
            "index": i,
            "version": ver,
            "hash": h_hex,
            "prev_link": link_state,
            "timestamp": ts,
            "mtp": mtp_state,
            "nbits": f"{nbits:08x}",
            "nonce": nonce,
            "meets_nbits_target": meets_target,
        })

    return {
        "ok": True,
        "header_count": count,
        "linked_pairs": linked,
        "broken_links": broken_links,
        "pow_target_ok": pow_ok,
        "pow_target_fail": pow_fail,
        "mtp_ok": mtp_ok,
        "mtp_fail": mtp_fail,
        "headers": summaries[:16],
        "note": "Header-chain checks verify linkage/nbits/MTP only—not UTXO, script, or PoS kernel validity.",
    }


def dissect_p2p_frame_hex(hex_str: str) -> dict:
    cleaned = "".join(ch for ch in hex_str if ch in "0123456789abcdefABCDEF")
    if len(cleaned) < 48:
        return {"ok": False, "error": "Need at least 24 bytes (48 hex chars) for a P2P header."}
    raw = bytes.fromhex(cleaned)
    hdr = raw[:24]
    payload = raw[24:]
    rx_magic = hdr[:4].hex()
    cmd = hdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
    declared_len = struct.unpack("<I", hdr[16:20])[0]
    rx_csum = hdr[20:24].hex()
    calc_csum = _double_sha256(payload)[:4].hex() if len(payload) == declared_len else None
    chain_match = next((k for k, cfg in CHAINS.items() if cfg["magic"] == rx_magic.lower()), "unknown")
    return {
        "ok": True,
        "magic": rx_magic,
        "chain_match": chain_match,
        "command": cmd,
        "declared_payload_bytes": declared_len,
        "actual_payload_bytes": len(payload),
        "checksum_rx": rx_csum,
        "checksum_calc": calc_csum,
        "checksum_valid": (calc_csum == rx_csum) if calc_csum is not None else False,
    }


def lint_capsule_bytes(raw_text: str) -> dict:
    return {
        "had_bom": raw_text.startswith("\ufeff"),
        "has_crlf": "\r\n" in raw_text,
        "trailing_whitespace": raw_text != raw_text.strip(),
        "byte_len_utf8": len(raw_text.encode("utf-8")),
    }


def verify_capsule_json(raw_text: str, expected_sha256: str | None = None) -> dict:
    lint = lint_capsule_bytes(raw_text)
    had_bom = lint["had_bom"]
    trimmed = raw_text.lstrip("\ufeff").strip()
    if not trimmed:
        return {"verdict": "EMPTY", "sha256": None, "had_bom": had_bom, "lint": lint, "digest_match": None, "details": "No capsule text provided."}
    digest = hashlib.sha256(trimmed.encode("utf-8")).hexdigest()
    digest_match = (digest.lower() == expected_sha256.strip().lower()) if expected_sha256 else None
    try:
        parsed = json.loads(trimmed)
    except json.JSONDecodeError as exc:
        return {"verdict": "INVALID_JSON", "sha256": digest, "had_bom": had_bom, "lint": lint, "digest_match": digest_match, "details": str(exc)}
    if expected_sha256 and digest_match is False:
        return {"verdict": "MISMATCH", "sha256": digest, "had_bom": had_bom, "lint": lint, "digest_match": False, "details": "SHA-256 digest mismatch."}
    chains = parsed.get("chains") if isinstance(parsed, dict) else None
    magic_checks = {}
    heights = {}
    if isinstance(chains, dict):
        for k, cfg in CHAINS.items():
            entry = chains.get(k)
            if isinstance(entry, dict):
                if "magic" in entry:
                    magic_checks[k] = str(entry["magic"]).lower() == cfg["magic"]
                if "consensus_height" in entry:
                    heights[k] = entry["consensus_height"]
    return {
        "verdict": "PASS",
        "sha256": digest,
        "had_bom": had_bom,
        "lint": lint,
        "digest_match": digest_match,
        "magic_checks": magic_checks,
        "heights": heights,
        "details": "Verified in RAM (zero disk writes).",
    }


def sync_capsule_heights_ram(capsule_text: str, latest_probes: dict) -> tuple[str, dict]:
    trimmed = capsule_text.lstrip("\ufeff").strip()
    parsed = json.loads(trimmed)
    chains = parsed.setdefault("chains", {})
    updated = {}
    for k in CHAINS:
        h = ((latest_probes.get(k) or {}).get("best") or {}).get("height")
        if isinstance(h, int):
            entry = chains.setdefault(k, {})
            prev = entry.get("consensus_height")
            entry["consensus_height"] = h
            updated[k] = {"prev": prev, "synced": h, "delta": (h - prev) if isinstance(prev, int) else None}
    parsed["generated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return json.dumps(parsed, indent=2), updated


def analyze_replay_blocks(blocks: list[dict], window_end: int | None = None) -> dict:
    sliced = blocks[:window_end] if window_end else blocks
    if not sliced:
        return {"count": 0}
    streak = max_streak = nbits_jumps = 0
    prev_nbits = None
    stakers: dict[str, int] = {}
    for b in sliced:
        if b.get("dt_sec", 60) <= 20:
            streak += 1
            max_streak = max(max_streak, streak)
        else:
            streak = 0
        nb = b.get("nbits")
        if prev_nbits is not None and nb != prev_nbits:
            nbits_jumps += 1
        prev_nbits = nb
        fp = b.get("staker_fp")
        if fp:
            stakers[fp] = stakers.get(fp, 0) + 1
    sizes = sorted(float(b.get("size_bytes", 0)) for b in sliced)
    total_sz = sum(sizes)
    gini = round((2 * sum((i + 1) * v for i, v in enumerate(sizes))) / (len(sizes) * total_sz) - (len(sizes) + 1) / len(sizes), 4) if total_sz > 0 else 0.0

    total_staker_blocks = sum(stakers.values())
    if total_staker_blocks > 0:
        shares = [c / total_staker_blocks for c in stakers.values()]
        hhi = round(sum(s * s for s in shares), 4)
        entropy = round(-sum(s * math.log2(s) for s in shares if s > 0), 4)
    else:
        hhi = entropy = 0.0

    top = max(stakers.items(), key=lambda kv: kv[1]) if stakers else None
    return {
        "count": len(sliced),
        "height_range": f"{sliced[0]['height']}..{sliced[-1]['height']}",
        "avg_dt_sec": round(sum(b.get("dt_sec", 0) for b in sliced) / len(sliced), 1),
        "max_flurry_streak": max_streak,
        "nbits_jumps": nbits_jumps,
        "latest_target": _nbits_to_target_hex(prev_nbits) if prev_nbits else None,
        "size_gini": gini,
        "staker_hhi": hhi,
        "staker_shannon_entropy_bits": entropy,
        "unique_stakers": len(stakers),
        "top_staker": {"fp": top[0], "blocks": top[1]} if top else None,
        "dt_series": [int(b.get("dt_sec", 0)) for b in sliced],
        "latest": sliced[-1],
    }


def inspect_blk_tail_readonly(path_str: str, tail_bytes: int = 65536) -> dict:
    p = Path(path_str)
    if not p.exists() or not p.is_file():
        return {"ok": False, "error": "File not found."}
    size = p.stat().st_size
    read_len = min(size, max(256, tail_bytes))
    with p.open("rb") as fh:
        fh.seek(max(0, size - read_len))
        buf = fh.read(read_len)

    magic_hits = {"BCC": 0, "BCCX": 0}
    frames = []
    pos = torn_frames = ts_regressions = linked_pairs = 0
    prev_hdr_hash = prev_ts = None
    magic_map = {bytes.fromhex(cfg["magic"]): k for k, cfg in CHAINS.items()}
    while pos + 8 <= len(buf):
        m = buf[pos : pos + 4]
        chain_match = magic_map.get(m)
        blk_len = struct.unpack("<I", buf[pos + 4 : pos + 8])[0]
        if chain_match:
            magic_hits[chain_match] += 1
            if pos + 8 + blk_len > len(buf):
                torn_frames += 1
                break
            hdr = buf[pos + 8 : pos + 8 + 80] if blk_len >= 80 else b""
            ver = struct.unpack("<i", hdr[0:4])[0] if len(hdr) >= 4 else None
            prev_hash = hdr[4:36][::-1].hex() if len(hdr) >= 36 else None
            ts = struct.unpack("<I", hdr[68:72])[0] if len(hdr) >= 72 else None
            if prev_hdr_hash is not None and prev_hash == prev_hdr_hash:
                linked_pairs += 1
            if prev_ts is not None and ts is not None and ts < prev_ts:
                ts_regressions += 1
            if len(hdr) == 80:
                prev_hdr_hash = _double_sha256(hdr)[::-1].hex()
            prev_ts = ts
            frames.append({"chain": chain_match, "size": blk_len, "ver": ver, "ts": ts})
            pos += 8 + blk_len
        else:
            pos += 1
    return {
        "ok": True,
        "mode": "read_only_rb",
        "file_size_bytes": size,
        "scanned_tail_bytes": len(buf),
        "magic_hits": magic_hits,
        "parsed_frames": len(frames),
        "linked_prev_hash_pairs": linked_pairs,
        "timestamp_regressions": ts_regressions,
        "torn_frames": torn_frames,
        "recent_frames": frames[-5:],
    }


def probe_endpoint(
    ip: str,
    family: int,
    port: int,
    magic_hex: str,
    proto_ver: int,
    connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
    version_timeout: float = DEFAULT_VERSION_TIMEOUT,
    gossip_timeout: float = DEFAULT_GOSSIP_TIMEOUT,
    stop_event: threading.Event | None = None,
    vantage: str = SEED_HOST,
) -> dict:
    fam_name = "IPv6" if family == socket.AF_INET6 else "IPv4"
    target = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
    res = {
        "vantage": vantage,
        "ip": ip,
        "family": fam_name,
        "tcp_ok": False,
        "latency_ms": None,
        "handshake_rtt_ms": None,
        "ping_rtt_ms": None,
        "status": "tcp_unreachable",
        "version": None,
        "services": None,
        "services_flags": [],
        "clock_skew_sec": None,
        "clock_suspect": False,
        "checksum_ok_frames": 0,
        "checksum_bad_frames": 0,
        "agent": None,
        "height": None,
        "gossip_addrs": 0,
        "gossip_v4": 0,
        "gossip_v6": 0,
        "gossip_routable": 0,
        "gossip_non_routable": 0,
        "gossip_frames": 0,
        "gossip_cmds": [],
        "gossip_peers": [],
        "gossip_parse": "none",
        "inv_total": 0,
        "inv_blocks": 0,
        "inv_tx": 0,
        "inv_samples": [],
        "timeouts": {"connect_s": connect_timeout, "version_s": version_timeout, "gossip_s": gossip_timeout},
        "error": None,
    }
    if stop_event and stop_event.is_set():
        res["status"] = "cancelled"
        return res
    t0 = time.perf_counter()
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(connect_timeout)
            sock.connect(target)
            res["tcp_ok"] = True
            res["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
            res["status"] = "tcp_open"

            now = int(time.time())
            services = 1
            ip_bytes = socket.inet_pton(socket.AF_INET6, ip) if family == socket.AF_INET6 else (b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip))
            payload = (
                struct.pack("<iQq", proto_ver, services, now)
                + struct.pack("<Q", services) + ip_bytes + struct.pack(">H", port)
                + struct.pack("<Q", services) + b"\x00" * 16 + struct.pack(">H", 0)
                + struct.pack("<Q", int(time.monotonic_ns()) & 0xFFFFFFFFFFFFFFFF)
                + _encode_varstr("/chainConnect-Helper/")
                + struct.pack("<i", 0)
                + b"\x01"
            )
            t_ver = time.perf_counter()
            sock.settimeout(version_timeout)
            sock.sendall(_p2p_msg(magic_hex, "version", payload))

            hdr = _recv_exact(sock, 24)
            if len(hdr) < 24:
                res["status"] = "no_version_reply"
                return res
            rx_magic = hdr[:4].hex()
            cmd = hdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
            length = struct.unpack("<I", hdr[16:20])[0]
            rx_csum = hdr[20:24]
            body = _recv_exact(sock, min(length, 131072))
            res["handshake_rtt_ms"] = round((time.perf_counter() - t_ver) * 1000, 1)

            if len(body) == length and _double_sha256(body)[:4] == rx_csum:
                res["checksum_ok_frames"] += 1
            else:
                res["checksum_bad_frames"] += 1

            if rx_magic != magic_hex.lower():
                res["status"] = f"magic_mismatch:{rx_magic}"
                return res

            if cmd == "version" and len(body) >= 85:
                res["version"] = struct.unpack("<i", body[0:4])[0]
                svc = struct.unpack("<Q", body[4:12])[0]
                peer_ts = struct.unpack("<q", body[12:20])[0]
                res["services"] = svc
                res["services_flags"] = _service_flags_desc(svc)
                skew = int(peer_ts - now)
                res["clock_skew_sec"] = skew
                res["clock_suspect"] = abs(skew) > 3600
                ua_len, ua_off = _read_compact_size(body, 80)
                if ua_len is not None and len(body) >= ua_off + ua_len + 4:
                    res["agent"] = body[ua_off : ua_off + ua_len].decode("utf-8", errors="replace")
                    res["height"] = struct.unpack("<i", body[ua_off + ua_len : ua_off + ua_len + 4])[0]
                    res["status"] = "live_handshake"

                sock.sendall(_p2p_msg(magic_hex, "verack", b""))
                nonce = struct.pack("<Q", int(time.monotonic_ns()) & 0xFFFFFFFFFFFFFFFF)
                t_ping = time.perf_counter()
                sock.sendall(_p2p_msg(magic_hex, "ping", nonce))
                sock.sendall(_p2p_msg(magic_hex, "getaddr", b""))

                deadline = time.monotonic() + gossip_timeout
                cmds = []
                seen_peers = set()
                try:
                    for _ in range(16):
                        if stop_event and stop_event.is_set():
                            break
                        rem = deadline - time.monotonic()
                        if rem <= 0:
                            break
                        sock.settimeout(min(gossip_timeout, rem))
                        ghdr = _recv_exact(sock, 24)
                        if len(ghdr) < 24:
                            break
                        gcmd = ghdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
                        glen = struct.unpack("<I", ghdr[16:20])[0]
                        gcsum = ghdr[20:24]
                        gbody = _recv_exact(sock, min(glen, 262144))
                        if len(gbody) == glen and _double_sha256(gbody)[:4] == gcsum:
                            res["checksum_ok_frames"] += 1
                        else:
                            res["checksum_bad_frames"] += 1
                        cmds.append(gcmd)
                        if gcmd == "pong" and res["ping_rtt_ms"] is None:
                            res["ping_rtt_ms"] = round((time.perf_counter() - t_ping) * 1000, 1)
                        elif gcmd == "addr" and gbody:
                            parsed = _parse_addr_entries(gbody)
                            res["gossip_addrs"] += parsed["count"]
                            res["gossip_v4"] += parsed["ipv4"]
                            res["gossip_v6"] += parsed["ipv6"]
                            res["gossip_routable"] += parsed["routable"]
                            res["gossip_non_routable"] += parsed["non_routable"]
                            res["gossip_parse"] = "partial" if glen > len(gbody) else parsed["parse"]
                            for p in parsed["peers"]:
                                key_p = (p["ip"], p["port"])
                                if key_p not in seen_peers:
                                    seen_peers.add(key_p)
                                    res["gossip_peers"].append(p)
                        elif gcmd == "inv" and gbody:
                            inv_p = _parse_inv_entries(gbody)
                            res["inv_total"] += inv_p["count"]
                            res["inv_blocks"] += inv_p["block"]
                            res["inv_tx"] += inv_p["tx"]
                            res["inv_samples"].extend(inv_p["items"][:6])
                except OSError:
                    pass
                res["gossip_frames"] = len(cmds)
                res["gossip_cmds"] = cmds
            else:
                res["status"] = f"cmd:{cmd}"
    except OSError as exc:
        res["error"] = str(exc)
        res["status"] = "tcp_unreachable"
    return res


def compute_quorum_score(rows: list[dict], hop_samples: list[dict], dedup_peers: list[dict]) -> dict:
    live = [r for r in rows if r.get("status") == "live_handshake"]
    vantages = sorted({r.get("vantage", "unknown") for r in live})
    heights = sorted({r["height"] for r in live if isinstance(r.get("height"), int)})
    agents = sorted({r["agent"] for r in live if r.get("agent")})
    services_set = sorted({r["services"] for r in live if r.get("services") is not None})
    height_spread = (max(heights) - min(heights)) if len(heights) >= 2 else 0
    disagreement = (len(heights) >= 2 and height_spread > 2) or len(services_set) > 1
    sc = _subnet_concentration(dedup_peers)
    hops_live = sum(1 for h in hop_samples if h.get("status") == "live_handshake")
    skew_ok = all(not r.get("clock_suspect", False) for r in live) if live else False

    score = 0
    if live:
        score += 30
    if len(vantages) >= 2:
        score += 20
    if not disagreement and live:
        score += 15
    if sc["unique_prefixes"] >= 3:
        score += 15
    elif sc["unique_prefixes"] >= 1:
        score += 5
    if skew_ok:
        score += 10
    if hops_live >= 1:
        score += 10

    return {
        "score_0_100": min(100, score),
        "live_endpoints": len(live),
        "live_vantages": vantages,
        "heights_observed": heights,
        "height_spread": height_spread,
        "agents_observed": agents,
        "services_observed": services_set,
        "disagreement_flag": disagreement,
        "clock_all_ok": skew_ok,
        "second_hop_live": hops_live,
        "unique_routable_prefixes": sc["unique_prefixes"],
    }


def parse_vantage_list(raw_text: str, default_port: int) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    for part in raw_text.replace("\n", ",").split(","):
        s = part.strip()
        if not s:
            continue
        if s.startswith("[") and "]:" in s:
            host, p_str = s[1:].split("]:", 1)
            port = int(p_str) if p_str.isdigit() else default_port
        elif s.count(":") == 1 and not s.startswith("["):
            host, p_str = s.split(":", 1)
            port = int(p_str) if p_str.isdigit() else default_port
        else:
            host, port = s, default_port
        out.append((host.strip(), port))
    return out


def probe_chain(
    key: str,
    connect_timeout: float = DEFAULT_CONNECT_TIMEOUT,
    version_timeout: float = DEFAULT_VERSION_TIMEOUT,
    gossip_timeout: float = DEFAULT_GOSSIP_TIMEOUT,
    stop_event: threading.Event | None = None,
    hop_cap: int = 0,
    extra_vantages: list[str] | None = None,
) -> dict:
    cfg = CHAINS[key]
    checked = utc_now()
    vantage_targets: list[tuple[str, int]] = [(SEED_HOST, cfg["port"])]
    if extra_vantages:
        for ev in extra_vantages:
            vantage_targets.extend(parse_vantage_list(ev, cfg["port"]))

    endpoints: list[tuple[str, int, str, int]] = []
    seen_ep: set[tuple[str, int]] = set()
    dns_errors: list[str] = []
    t_dns = time.perf_counter()
    for v_host, v_port in vantage_targets:
        try:
            for fam, _, _, _, sockaddr in socket.getaddrinfo(v_host, v_port, type=socket.SOCK_STREAM):
                ip = sockaddr[0]
                if (ip, v_port) not in seen_ep:
                    seen_ep.add((ip, v_port))
                    endpoints.append((v_host, fam, ip, v_port))
        except OSError as exc:
            dns_errors.append(f"{v_host}:{v_port} -> {exc}")
    dns_ms = round((time.perf_counter() - t_dns) * 1000, 1)

    rows = [
        probe_endpoint(ip, fam, v_port, cfg["magic"], cfg["protocol_version"], connect_timeout, version_timeout, gossip_timeout, stop_event, vantage=v_host)
        for v_host, fam, ip, v_port in endpoints
    ]
    v4_rows = [r for r in rows if r["family"] == "IPv4"]
    v6_rows = [r for r in rows if r["family"] == "IPv6"]

    def rollup(rlist: list[dict]) -> dict:
        if not rlist:
            return {"status": "no_record", "latency_ms": None, "height": None, "agent": None, "gossip_addrs": 0, "verified_ips": []}
        hs = [r for r in rlist if r["status"] == "live_handshake"]
        if hs:
            best = min(hs, key=lambda r: r["latency_ms"] if r["latency_ms"] is not None else 999999)
            return {
                "status": "live_handshake",
                "latency_ms": best["latency_ms"],
                "height": best["height"],
                "agent": best["agent"],
                "gossip_addrs": sum(r["gossip_addrs"] for r in rlist),
                "verified_ips": [r["ip"] for r in hs],
            }
        op = [r for r in rlist if r["tcp_ok"]]
        if op:
            best = min(op, key=lambda r: r["latency_ms"] if r["latency_ms"] is not None else 999999)
            return {"status": best["status"], "latency_ms": best["latency_ms"], "height": None, "agent": None, "gossip_addrs": 0, "verified_ips": []}
        return {"status": "tcp_unreachable", "latency_ms": None, "height": None, "agent": None, "gossip_addrs": 0, "verified_ips": []}

    v4_roll = rollup(v4_rows)
    v6_roll = rollup(v6_rows)
    live = [x for x in (v4_roll, v6_roll) if x["status"] == "live_handshake"]
    best = min(live, key=lambda x: x["latency_ms"] if x["latency_ms"] is not None else 999999, default=None)

    dedup_peers: dict[tuple[str, int], dict] = {}
    all_cmds: list[str] = []
    rtts: list[float] = []
    pings: list[float] = []
    skews: list[int] = []
    cross_family = []
    csum_ok = csum_bad = inv_total = inv_blocks = inv_tx = 0
    for r in rows:
        all_cmds.extend(r.get("gossip_cmds") or [])
        csum_ok += r.get("checksum_ok_frames", 0)
        csum_bad += r.get("checksum_bad_frames", 0)
        inv_total += r.get("inv_total", 0)
        inv_blocks += r.get("inv_blocks", 0)
        inv_tx += r.get("inv_tx", 0)
        if r.get("handshake_rtt_ms") is not None:
            rtts.append(float(r["handshake_rtt_ms"]))
        if r.get("ping_rtt_ms") is not None:
            pings.append(float(r["ping_rtt_ms"]))
        if r.get("clock_skew_sec") is not None:
            skews.append(int(r["clock_skew_sec"]))
        for p in r.get("gossip_peers") or []:
            dedup_peers[(p["ip"], p["port"])] = p
            if r["family"] == "IPv6" and p["kind"] == "routable_v4":
                cross_family.append(p["ip"])

    hop_samples = []
    if hop_cap > 0 and not (stop_event and stop_event.is_set()):
        seen_ips = {ip for _, _, ip, _ in endpoints}
        candidates = [p for p in dedup_peers.values() if str(p.get("kind", "")).startswith("routable") and p["ip"] not in seen_ips][:hop_cap]
        for p in candidates:
            if stop_event and stop_event.is_set():
                break
            fam = socket.AF_INET6 if ":" in p["ip"] else socket.AF_INET
            port_try = p["port"] if 1 <= p["port"] <= 65535 else cfg["port"]
            hr = probe_endpoint(p["ip"], fam, port_try, cfg["magic"], cfg["protocol_version"], min(connect_timeout, 5.0), min(version_timeout, 4.0), 1.0, stop_event, vantage="2nd_hop")
            hop_samples.append({
                "ip": p["ip"],
                "port": port_try,
                "status": hr["status"],
                "height": hr["height"],
                "agent": hr["agent"],
                "latency_ms": hr["latency_ms"],
            })

    peer_list = list(dedup_peers.values())
    quorum = compute_quorum_score(rows, hop_samples, peer_list)
    eclipse = _eclipse_telemetry(peer_list)

    tier2_forensics = {
        "unique_gossip_peers": len(dedup_peers),
        "routable_gossip_peers": sum(1 for p in peer_list if p["kind"].startswith("routable")),
        "non_routable_gossip_peers": sum(1 for p in peer_list if p["kind"] == "non_routable"),
        "cross_family_v4_via_v6_count": len(set(cross_family)),
        "inv_total": inv_total,
        "inv_blocks": inv_blocks,
        "inv_tx": inv_tx,
        "subnet_concentration": eclipse["prefix_buckets"],
        "eclipse_telemetry": eclipse,
        "checksum_ok_frames": csum_ok,
        "checksum_bad_frames": csum_bad,
        "control_cmds_seen": sorted(set(all_cmds)),
        "rtt_p50_ms": _percentile(rtts, 0.50),
        "rtt_p95_ms": _percentile(rtts, 0.95),
        "ping_p50_ms": _percentile(pings, 0.50),
        "clock_skew_range_sec": [min(skews), max(skews)] if skews else None,
        "agents_observed": sorted({r["agent"] for r in rows if r.get("agent")}),
        "second_hop_samples": hop_samples,
        "quorum": quorum,
    }

    if v6_roll["status"] == "live_handshake" and v4_roll["status"] != "live_handshake":
        triage = {"state": "ASYMMETRIC_IPV6_LIVE", "assurance": "HIGH_IPV6_SEED", "advice": "IPv6 handshakes cleanly; direct IPv4 timed out (upstream/ISP/CGNAT). Prefer IPv6-primary addnode=."}
    elif v4_roll["status"] == "live_handshake" and v6_roll["status"] == "live_handshake":
        triage = {"state": "DUAL_STACK_HEALTHY", "assurance": "MAXIMUM", "advice": "Both IPv4 and IPv6 verified."}
    elif v4_roll["status"] == "live_handshake":
        triage = {"state": "IPV4_ONLY_LIVE", "assurance": "GOOD", "advice": "IPv4 verified; IPv6 unavailable."}
    else:
        triage = {"state": "UNREACHABLE", "assurance": "CAPSULE_ONLY", "advice": "Rely on verified Tier 0 capsule/snapshot."}

    return {
        "chain": key,
        "port": cfg["port"],
        "magic": cfg["magic"],
        "checked_at": checked,
        "vantages_requested": [f"{h}:{p}" for h, p in vantage_targets],
        "dns_ok": bool(rows),
        "dns_ms": dns_ms,
        "dns_errors": dns_errors,
        "ipv4_status": v4_roll["status"],
        "ipv6_status": v6_roll["status"],
        "ipv4": v4_roll,
        "ipv6": v6_roll,
        "rows": rows,
        "best": best,
        "gossip_total": sum(r["gossip_addrs"] for r in rows),
        "tier2_forensics": tier2_forensics,
        "tier4_triage": triage,
    }


def diff_capsules(old_text: str, new_text: str) -> dict:
    v_old = verify_capsule_json(old_text)
    v_new = verify_capsule_json(new_text)
    deltas = {}
    for k in CHAINS:
        h_old = (v_old.get("heights") or {}).get(k)
        h_new = (v_new.get("heights") or {}).get(k)
        m_old = (v_old.get("magic_checks") or {}).get(k)
        m_new = (v_new.get("magic_checks") or {}).get(k)
        height_delta = (h_new - h_old) if (isinstance(h_old, int) and isinstance(h_new, int)) else None
        deltas[k] = {
            "height_old": h_old,
            "height_new": h_new,
            "height_delta": height_delta,
            "reorg_or_rollback_flag": isinstance(height_delta, int) and height_delta < 0,
            "magic_ok_old": m_old,
            "magic_ok_new": m_new,
        }
    return {
        "old_sha256": v_old.get("sha256"),
        "new_sha256": v_new.get("sha256"),
        "bom_changed": v_old.get("had_bom") != v_new.get("had_bom"),
        "chains": deltas,
    }


def build_capsule_receipt(capsule_text: str, probe_results: dict | None = None) -> dict:
    ver = verify_capsule_json(capsule_text)
    live_heights = {k: ((probe_results.get(k) or {}).get("best") or {}).get("height") for k in CHAINS} if probe_results else {}
    capsule_heights = ver.get("heights") or {}
    height_deltas = {
        k: (live_heights[k] - capsule_heights[k])
        for k in CHAINS
        if isinstance(live_heights.get(k), int) and isinstance(capsule_heights.get(k), int)
    }
    reg_canonical = json.dumps(CHAINS, sort_keys=True).encode("utf-8")
    manifest = {
        "schema": "chainconnect.capsule.receipt",
        "generated_at_utc": utc_now(),
        "seed_host": SEED_HOST,
        "registry_sha256": hashlib.sha256(reg_canonical).hexdigest(),
        "build_attestation": {
            "python": platform.python_version(),
            "os": platform.system(),
            "chains": {k: {"port": v["port"], "magic": v["magic"]} for k, v in CHAINS.items()},
        },
        "capsule_sha256": ver.get("sha256"),
        "capsule_verdict": ver.get("verdict"),
        "magic_checks": ver.get("magic_checks"),
        "heights": capsule_heights,
        "live_probe_heights": live_heights if probe_results else None,
        "live_vs_capsule_delta": height_deltas if probe_results else None,
        "probe_snapshot_sha256": None,
        "disclaimer": "Wire proof only (P2P reachability/magic/checksum/gossip/header math); does not assert full-node consensus or mining validity.",
    }
    if probe_results:
        raw_p = json.dumps(probe_results, sort_keys=True).encode("utf-8")
        manifest["probe_snapshot_sha256"] = hashlib.sha256(raw_p).hexdigest()
    manifest["receipt_sha256"] = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode("utf-8")).hexdigest()
    return manifest


def verify_receipt_manifest(receipt_obj: dict, capsule_text: str | None = None) -> dict:
    expected = receipt_obj.get("receipt_sha256")
    candidate = {k: v for k, v in receipt_obj.items() if k != "receipt_sha256"}
    calc = hashlib.sha256(json.dumps(candidate, sort_keys=True).encode("utf-8")).hexdigest()
    hash_ok = isinstance(expected, str) and expected.lower() == calc.lower()
    cap_match = None
    if capsule_text is not None:
        v = verify_capsule_json(capsule_text)
        cap_match = (v.get("sha256") == receipt_obj.get("capsule_sha256"))
    return {"receipt_hash_ok": hash_ok, "receipt_sha256_calc": calc, "capsule_sha256_match": cap_match}


def build_deterministic_bundle_bytes(capsule_text: str, probe_results: dict | None = None, redact_ips: bool = True, history_count: int = 0) -> tuple[bytes, str]:
    cap_clean = capsule_text.lstrip("\ufeff").strip() + "\n"
    rcpt = build_capsule_receipt(cap_clean, probe_results)
    doc_card = build_doctor_card(probe_results or {}, redact_ips=redact_ips, history_count=history_count)
    files: dict[str, bytes] = {
        "capsule.json": cap_clean.encode("utf-8"),
        "receipt.json": (json.dumps(rcpt, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        "doctor_card.md": doc_card.encode("utf-8"),
        "chain_registry.json": (export_chain_registry_json() + "\n").encode("utf-8"),
    }
    for k, cfg in CHAINS.items():
        conf_name = cfg.get("conf", f"{k.lower()}.conf")
        files[conf_name] = build_conf_snippet(k, (probe_results or {}).get(k), "safe_observer").encode("utf-8")

    manifest_lines = [f"{hashlib.sha256(files[fname]).hexdigest()}  {fname}" for fname in sorted(files.keys())]
    files["MANIFEST.sha256"] = ("\n".join(manifest_lines) + "\n").encode("utf-8")

    buf = io.BytesIO()
    fixed_dt = (2026, 12, 19, 0, 0, 0)
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fname in sorted(files.keys()):
            zf.writestr(zipfile.ZipInfo(filename=fname, date_time=fixed_dt), files[fname])
    bundle_bytes = buf.getvalue()
    return bundle_bytes, hashlib.sha256(bundle_bytes).hexdigest()


def compare_polls_ram(history: list[dict]) -> dict:
    if len(history) < 2:
        return {"polls_in_ram": len(history), "status": "need_at_least_2_polls"}
    prev, curr = history[-2], history[-1]
    out = {"polls_in_ram": len(history), "prev_ts": prev["ts"], "curr_ts": curr["ts"], "chains": {}}
    for k in CHAINS:
        ph = prev["heights"].get(k)
        ch = curr["heights"].get(k)
        delta = (ch - ph) if (isinstance(ph, int) and isinstance(ch, int)) else None
        out["chains"][k] = {"prev_height": ph, "curr_height": ch, "delta": delta, "advancing": isinstance(delta, int) and delta > 0}
    return out


def audit_conf_text(conf_text: str) -> list[str]:
    warnings = []
    for line in conf_text.splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.lower().startswith("rpcpassword=") or s.lower().startswith("rpcuser="):
            warnings.append("RPC credentials detected; keep server=0 for observer nodes.")
        if s.lower() == "server=1":
            warnings.append("server=1 exposes RPC listener.")
        if s.lower().startswith("maxconnections="):
            try:
                if int(s.split("=", 1)[1]) < 4:
                    warnings.append("maxconnections < 4 may stall sync.")
            except ValueError:
                pass
    return warnings


def build_conf_snippet(key: str, data: dict | None, profile: str = "safe_observer") -> str:
    cfg = CHAINS[key]
    stamp = data["checked_at"] if data and data.get("checked_at") else utc_now()
    listen_val = "0" if profile == "safe_observer" else "1"
    lines = [
        f"# {cfg['label']} ({cfg['conf']}) - check {stamp}",
        f"# magic={cfg['magic']} port={cfg['port']} profile={profile}",
        "server=0",
        f"listen={listen_val}",
        f"addnode={SEED_HOST}:{cfg['port']}",
    ]
    if data:
        v4_ips = data["ipv4"].get("verified_ips") or []
        v6_ips = data["ipv6"].get("verified_ips") or []
        order = (v6_ips, v4_ips) if profile in ("auto", "ipv6_primary", "safe_observer") else (v4_ips, v6_ips)
        for grp in order:
            for ip in grp:
                lines.append(f"addnode=[{ip}]:{cfg['port']}" if ":" in ip else f"addnode={ip}:{cfg['port']}")
        if not v4_ips:
            lines.append("# NOTE: Direct IPv4 timed out on last probe; omitted from verified addnode list.")
    lines.append("# Pre-flight: verify NTP clock, firewall, and independent source code before enabling full daemon.")
    return "\n".join(lines) + "\n"


def build_doctor_card(results: dict, redact_ips: bool = True, history_count: int = 0) -> str:
    lines = [
        "chainConnect Doctor Card",
        f"Seed: {SEED_HOST} | Redacted: {redact_ips} | Polls in RAM: {history_count}",
    ]
    for k in CHAINS:
        d = results.get(k)
        if not d:
            lines.append(f"- {k}: pending")
            continue
        triage = d.get("tier4_triage") or {}
        t2 = d.get("tier2_forensics") or {}
        q = t2.get("quorum") or {}
        ecl = t2.get("eclipse_telemetry") or {}
        best = d.get("best") or {}
        ips = best.get("verified_ips") or []
        ip_label = "none" if not ips else (", ".join(_redact_ip(ip) for ip in ips) if redact_ips else ", ".join(ips))
        hops = len(t2.get("second_hop_samples") or [])
        lines.append(
            f"- {k} (:{d['port']} magic={d['magic']}): {triage.get('state')} | "
            f"height={best.get('height')} | quorum={q.get('score_0_100', 0)}/100 (disagree={q.get('disagreement_flag')}) | "
            f"eclipse_suspect={ecl.get('eclipse_suspect')} | gossip={d['gossip_total']} (uniq_routable={t2.get('routable_gossip_peers')}, inv={t2.get('inv_total', 0)}, hops={hops}) | "
            f"csum_ok={t2.get('checksum_ok_frames')} bad={t2.get('checksum_bad_frames')} | "
            f"rtt_p50={t2.get('rtt_p50_ms')}ms | ping_p50={t2.get('ping_p50_ms')}ms | "
            f"verified={ip_label}"
        )
    return "\n".join(lines) + "\n"


def _draw_sparkline(canvas: tk.Canvas, values: list[float], title: str, stroke: str = "#2563eb") -> None:
    canvas.delete("all")
    w = max(200, canvas.winfo_width() or 900)
    h = max(60, canvas.winfo_height() or 90)
    canvas.create_rectangle(1, 1, w - 1, h - 1, outline="#cbd5e1", fill="#f8fafc")
    canvas.create_text(10, 12, anchor="w", text=title, fill="#0f172a", font=("Consolas", 8, "bold"))
    if len(values) < 2:
        canvas.create_text(w // 2, h // 2, text="Waiting for >= 2 samples", fill="#64748b", font=("Consolas", 8))
        return
    lo, hi = min(values), max(values)
    span = (hi - lo) if hi != lo else 1.0
    pad_x, pad_top, pad_bot = 14, 24, 12
    plot_w = max(10, w - pad_x * 2)
    plot_h = max(10, h - pad_top - pad_bot)
    pts = []
    for i, v in enumerate(values):
        x = pad_x + (i / (len(values) - 1)) * plot_w
        y = pad_top + plot_h - ((v - lo) / span) * plot_h
        pts.extend((x, y))
    canvas.create_line(*pts, fill=stroke, width=2)
    canvas.create_text(w - 10, 12, anchor="e", text=f"min={lo:.1f} max={hi:.1f}", fill="#475569", font=("Consolas", 8))


def run_offline_self_test() -> dict:
    cap_txt = json.dumps(SAMPLE_CAPSULE)
    v = verify_capsule_json(cap_txt, hashlib.sha256(cap_txt.encode("utf-8")).hexdigest())
    d = diff_capsules(cap_txt, cap_txt)
    r_bcc = analyze_replay_blocks(SAMPLE_CAPSULE["chains"]["BCC"]["replay_blocks"])
    r_bccx = analyze_replay_blocks(SAMPLE_CAPSULE["chains"]["BCCX"]["replay_blocks"])
    rcpt = build_capsule_receipt(cap_txt)
    rv = verify_receipt_manifest(rcpt, cap_txt)
    hdr_hex = _p2p_msg(CHAINS["BCC"]["magic"], "verack", b"").hex()
    dis = dissect_p2p_frame_hex(hdr_hex)
    sig = sign_capsule_hmac(cap_txt, "test-secret")
    sig_ok = verify_capsule_hmac(cap_txt, "test-secret", sig["signature"])["ok"]
    ed = verify_capsule_ed25519(cap_txt, "invalid", "invalid")
    reg_json = export_chain_registry_json()
    reg_ok = load_chain_registry_json(reg_json)["ok"]
    bundle_bytes, root_sha = build_deterministic_bundle_bytes(cap_txt)
    ecl = _eclipse_telemetry([
        {"ip": "203.0.113.1", "kind": "routable_v4", "ts": 1700000000},
        {"ip": "203.0.113.2", "kind": "routable_v4", "ts": 1700000020},
        {"ip": "203.0.113.3", "kind": "routable_v4", "ts": 1700000040},
        {"ip": "203.0.113.4", "kind": "routable_v4", "ts": 1700000060},
    ])

    h1 = struct.pack("<i32s32sIII", 1, b"\x00" * 32, b"\x11" * 32, 1700000000, 0x207FFFFF, 1)
    h1_hash = _double_sha256(h1)
    h2 = struct.pack("<i32s32sIII", 1, h1_hash, b"\x22" * 32, 1700000060, 0x207FFFFF, 2)
    spv = verify_headers_spv_hex((h1 + h2).hex())

    ok = (
        v["verdict"] == "PASS"
        and r_bcc["count"] == 10
        and r_bccx["count"] == 6
        and rv["capsule_sha256_match"] is True
        and sig_ok is True
        and isinstance(ed.get("scheme"), str)
        and dis["checksum_valid"] is True
        and reg_ok is True
        and len(bundle_bytes) > 0 and len(root_sha) == 64
        and ecl["eclipse_suspect"] is True
        and spv["linked_pairs"] == 1
    )
    return {
        "ok": ok,
        "checks": {
            "capsule": v["verdict"],
            "registry_ok": reg_ok,
            "hmac_ok": sig_ok,
            "ed25519_checked": True,
            "eclipse_suspect_detected": ecl["eclipse_suspect"],
            "bundle_sha256_len": len(root_sha),
            "spv_linked_pairs": spv["linked_pairs"],
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=APP_TITLE)
    parser.add_argument("--self-test", action="store_true", help="Zero-socket CI self-test.")
    parser.add_argument("--once", action="store_true", help="Tier 1/2/4: run dual-stack probe once.")
    parser.add_argument("--extra-vantage", action="append", help="Extra seed/peer host[:port] for multi-vantage quorum.")
    parser.add_argument("--hop-cap", type=int, default=0, help="Opt-in 2nd-hop gossip probe cap (0=disabled).")
    parser.add_argument("--json", action="store_true", help="Output JSON.")
    parser.add_argument("--conf", choices=list(DEFAULT_CHAINS.keys()), help="Tier 4: verified-only addnode snippet.")
    parser.add_argument("--profile", choices=["safe_observer", "auto", "ipv6_primary", "ipv4_first"], default="safe_observer")
    parser.add_argument("--doctor-card", action="store_true", help="Tier 5: sanitized doctor card.")
    parser.add_argument("--raw-ips", action="store_true", help="Include unredacted IPs in --doctor-card.")
    parser.add_argument("--registry", metavar="FILE", help="Load external chain-registry JSON.")
    parser.add_argument("--registry-sha256", help="Pinned SHA-256 for --registry.")
    parser.add_argument("--verify-capsule", metavar="FILE", help="Tier 0: verify capsule JSON offline.")
    parser.add_argument("--sha256", help="Expected SHA-256 digest.")
    parser.add_argument("--diff-capsule", nargs=2, metavar=("OLD", "NEW"), help="Tier 3: diff two capsule JSON files.")
    parser.add_argument("--blk-tail", metavar="BLK_FILE", help="Tier 0: read-only ('rb') blk*.dat tail check.")
    parser.add_argument("--verify-headers-hex", metavar="HEX", help="Tier 0: SPV-style 80-byte header verifier.")
    parser.add_argument("--receipt", metavar="FILE", help="Tier 3: emit RAM receipt manifest for capsule file.")
    parser.add_argument("--verify-receipt", metavar="RECEIPT_FILE", help="Tier 3: verify detached receipt structure.")
    parser.add_argument("--dissect-hex", metavar="HEX", help="Tier 2: dissect raw P2P frame hex offline.")
    parser.add_argument("--sample-replay", choices=list(DEFAULT_CHAINS.keys()), help="Tier 0: deterministic replay & PoS metrics.")
    parser.add_argument("--export-bundle", metavar="ZIP_FILE", help="Tier 3: write deterministic verification ZIP bundle.")
    parser.add_argument("--connect-timeout", type=float, default=DEFAULT_CONNECT_TIMEOUT)
    parser.add_argument("--version-timeout", type=float, default=DEFAULT_VERSION_TIMEOUT)
    parser.add_argument("--gossip-timeout", type=float, default=DEFAULT_GOSSIP_TIMEOUT)
    args = parser.parse_args(argv)

    if args.registry:
        res_reg = load_chain_registry_json(Path(args.registry).read_text(encoding="utf-8"), args.registry_sha256)
        if not res_reg.get("ok"):
            print(json.dumps(res_reg, indent=2))
            return 1
    if args.self_test:
        res = run_offline_self_test()
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1
    if args.verify_capsule:
        raw = Path(args.verify_capsule).read_text(encoding="utf-8")
        print(json.dumps(verify_capsule_json(raw, args.sha256), indent=2))
        return 0
    if args.diff_capsule:
        old_t = Path(args.diff_capsule[0]).read_text(encoding="utf-8")
        new_t = Path(args.diff_capsule[1]).read_text(encoding="utf-8")
        print(json.dumps(diff_capsules(old_t, new_t), indent=2))
        return 0
    if args.blk_tail:
        print(json.dumps(inspect_blk_tail_readonly(args.blk_tail), indent=2))
        return 0
    if args.verify_headers_hex:
        print(json.dumps(verify_headers_spv_hex(args.verify_headers_hex), indent=2))
        return 0
    if args.receipt:
        raw = Path(args.receipt).read_text(encoding="utf-8")
        print(json.dumps(build_capsule_receipt(raw), indent=2))
        return 0
    if args.verify_receipt:
        obj = json.loads(Path(args.verify_receipt).read_text(encoding="utf-8"))
        cap_txt = Path(args.verify_capsule).read_text(encoding="utf-8") if args.verify_capsule else None
        print(json.dumps(verify_receipt_manifest(obj, cap_txt), indent=2))
        return 0
    if args.dissect_hex:
        print(json.dumps(dissect_p2p_frame_hex(args.dissect_hex), indent=2))
        return 0
    if args.sample_replay:
        blocks = ((SAMPLE_CAPSULE["chains"].get(args.sample_replay) or {}).get("replay_blocks")) or []
        print(json.dumps(analyze_replay_blocks(blocks), indent=2))
        return 0
    if args.export_bundle:
        b_bytes, root_sha = build_deterministic_bundle_bytes(json.dumps(SAMPLE_CAPSULE), None, redact_ips=not args.raw_ips, history_count=0)
        Path(args.export_bundle).write_bytes(b_bytes)
        print(json.dumps({"ok": True, "bundle": args.export_bundle, "root_sha256": root_sha}, indent=2))
        return 0
    if args.once or args.json or args.conf or args.doctor_card:
        out = {
            k: probe_chain(k, args.connect_timeout, args.version_timeout, args.gossip_timeout, hop_cap=args.hop_cap, extra_vantages=args.extra_vantage)
            for k in CHAINS
        }
        if args.conf:
            sys.stdout.write(build_conf_snippet(args.conf, out[args.conf], args.profile))
        elif args.doctor_card:
            sys.stdout.write(build_doctor_card(out, redact_ips=not args.raw_ips, history_count=1))
        else:
            print(json.dumps(out, indent=2))
        return 0

    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("1280x880")
    _apply_window_icon(root)

    history: list[dict] = []
    rtt_history: list[float] = []
    skew_history: list[float] = []
    latest: dict[str, dict] = {}
    stop_event = threading.Event()

    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure("TierBtn.TButton", font=("Segoe UI", 9, "bold"), padding=(10, 6))
    style.configure("TierActive.TButton", font=("Segoe UI", 9, "bold"), padding=(10, 6), background="#2563eb", foreground="#ffffff")
    style.map("TierActive.TButton", background=[("active", "#1d4ed8")])
    style.layout("Hidden.TNotebook.Tab", [])
    style.configure("Hidden.TNotebook", tabmargins=0)

    status_var = tk.StringVar(value="MODE: AIR-GAPPED (Tier 0 Default)")
    parity_var = tk.StringVar(value="BCC: pending | BCCX: pending")

    hdr_bar = tk.Frame(root, bg="#111827")
    hdr_bar.pack(fill="x")
    tk.Label(hdr_bar, textvariable=status_var, fg="#a7f3d0", bg="#111827", font=("Consolas", 9, "bold")).pack(side="left", padx=12, pady=6)
    tk.Label(hdr_bar, textvariable=parity_var, fg="#e5e7eb", bg="#111827", font=("Consolas", 9)).pack(side="right", padx=12, pady=6)

    tier_bar = tk.Frame(root, bg="#e5e7eb", relief="groove", bd=1)
    tier_bar.pack(fill="x", padx=12, pady=(8, 0))

    nb = ttk.Notebook(root, style="Hidden.TNotebook")
    nb.pack(fill="both", expand=True, padx=12, pady=(4, 12))

    tier_labels = [
        "Tier 0: Capsule & SPV Lab",
        "Tier 1: Multi-Vantage Probe",
        "Tier 2: Wire, Eclipse & Sparklines",
        "Tier 3: Lineage, Signing & Bundle",
        "Tier 4: Onboarding & Registry",
        "Tier 5: Doctor & Proof Matrix",
    ]
    tabs = [tk.Frame(nb) for _ in range(6)]
    tier_buttons: list[ttk.Button] = []

    def select_tier(idx: int) -> None:
        nb.select(idx)
        for i, btn in enumerate(tier_buttons):
            btn.configure(style="TierActive.TButton" if i == idx else "TierBtn.TButton")

    for idx, (tab, lbl) in enumerate(zip(tabs, tier_labels)):
        nb.add(tab, text=lbl)
        btn = ttk.Button(tier_bar, text=lbl, style="TierBtn.TButton", command=lambda i=idx: select_tier(i))
        btn.pack(side="left", padx=3, pady=5)
        tier_buttons.append(btn)
    select_tier(0)

    t0_tab, t1_tab, t2_tab, t3_tab, t4_tab, t5_tab = tabs

    top0 = tk.Frame(t0_tab)
    top0.pack(fill="x", padx=8, pady=(8, 0))
    sha_var = tk.StringVar()
    replay_chain_var = tk.StringVar(value="BCC")
    tk.Label(top0, text="Expected SHA-256:").pack(side="left")
    tk.Entry(top0, textvariable=sha_var, width=54).pack(side="left", padx=6)

    cap_box = scrolledtext.ScrolledText(t0_tab, font=("Consolas", 9), height=13, wrap="none")
    cap_box.pack(fill="both", expand=True, padx=8, pady=6)
    cap_box.insert("1.0", json.dumps(SAMPLE_CAPSULE, indent=2))
    out0 = scrolledtext.ScrolledText(t0_tab, font=("Consolas", 9), height=9, wrap="word")
    out0.pack(fill="x", padx=8, pady=(0, 8))
    bar0 = tk.Frame(t0_tab)
    bar0.pack(fill="x", padx=8, pady=(0, 8))

    def load_capsule_ui() -> None:
        f = filedialog.askopenfilename(title="Load capsule JSON into RAM", filetypes=[("JSON files", "*.json"), ("All files", "*.*")])
        if f:
            cap_box.delete("1.0", "end")
            cap_box.insert("1.0", Path(f).read_text(encoding="utf-8"))
            verify_ui()

    def export_capsule_ui() -> None:
        f = filedialog.asksaveasfilename(title="Export capsule JSON", defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if f:
            Path(f).write_text(cap_box.get("1.0", "end").strip() + "\n", encoding="utf-8")
            messagebox.showinfo("Exported", "Capsule JSON exported.")

    def verify_ui() -> None:
        res = verify_capsule_json(cap_box.get("1.0", "end"), sha_var.get().strip() or None)
        out0.delete("1.0", "end")
        out0.insert("1.0", json.dumps(res, indent=2))

    def blk_ui() -> None:
        f = filedialog.askopenfilename(title="Select blk*.dat (read-only)", filetypes=[("DAT files", "*.dat"), ("All files", "*.*")])
        if f:
            out0.delete("1.0", "end")
            out0.insert("1.0", json.dumps(inspect_blk_tail_readonly(f), indent=2))

    def sync_heights_ui() -> None:
        if not latest:
            messagebox.showinfo("No Probe", "Run a Tier 1 probe first to sync live heights into RAM.")
            return
        try:
            updated_txt, delta = sync_capsule_heights_ram(cap_box.get("1.0", "end"), latest)
            cap_box.delete("1.0", "end")
            cap_box.insert("1.0", updated_txt)
            out0.delete("1.0", "end")
            out0.insert("1.0", json.dumps({"synced_in_ram": delta}, indent=2))
            refresh_tiers()
        except Exception as exc:
            messagebox.showerror("Sync Failed", str(exc))

    def replay_chain_ui() -> None:
        chain_key = replay_chain_var.get()
        try:
            parsed = json.loads(cap_box.get("1.0", "end").lstrip("\ufeff").strip() or "{}")
            blocks = (((parsed.get("chains") or {}).get(chain_key) or {}).get("replay_blocks")) or []
        except Exception:
            blocks = []
        if not blocks:
            blocks = ((SAMPLE_CAPSULE["chains"].get(chain_key) or {}).get("replay_blocks")) or []
        metrics = analyze_replay_blocks(blocks)
        out0.delete("1.0", "end")
        out0.insert("1.0", json.dumps({"chain": chain_key, "metrics": metrics, "notes": POS_RESEARCH_NOTES}, indent=2))

    ttk.Button(bar0, text="Load Capsule", command=load_capsule_ui).pack(side="left", padx=3)
    ttk.Button(bar0, text="Export Capsule", command=export_capsule_ui).pack(side="left", padx=3)
    ttk.Button(bar0, text="Verify (RAM)", command=verify_ui).pack(side="left", padx=3)
    ttk.Combobox(bar0, textvariable=replay_chain_var, values=list(CHAINS.keys()), width=7, state="readonly").pack(side="left", padx=(6, 2))
    ttk.Button(bar0, text="PoS Replay", command=replay_chain_ui).pack(side="left", padx=3)
    ttk.Button(bar0, text="Inspect blk*.dat (rb)", command=blk_ui).pack(side="left", padx=3)
    ttk.Button(bar0, text="Sync Live Heights", command=sync_heights_ui).pack(side="left", padx=3)
    ttk.Button(bar0, text="Self-Test", command=lambda: (out0.delete("1.0", "end"), out0.insert("1.0", json.dumps(run_offline_self_test(), indent=2)))).pack(side="left", padx=3)

    box1 = scrolledtext.ScrolledText(t1_tab, font=("Consolas", 9), wrap="none")
    box2 = scrolledtext.ScrolledText(t2_tab, font=("Consolas", 9), wrap="none")
    box3 = scrolledtext.ScrolledText(t3_tab, font=("Consolas", 9), wrap="none")
    box4 = scrolledtext.ScrolledText(t4_tab, font=("Consolas", 9), wrap="word")
    box5 = scrolledtext.ScrolledText(t5_tab, font=("Consolas", 9), wrap="word")
    redact_var = tk.BooleanVar(value=True)
    profile_var = tk.StringVar(value="safe_observer")
    hop_var = tk.StringVar(value="0")
    extra_vantage_var = tk.StringVar()

    spark_frame = tk.Frame(t2_tab)
    spark_frame.pack(fill="x", padx=8, pady=(6, 0))
    c_rtt = tk.Canvas(spark_frame, height=76, bg="#f8fafc", highlightthickness=0)
    c_skew = tk.Canvas(spark_frame, height=76, bg="#f8fafc", highlightthickness=0)
    c_rtt.pack(side="left", fill="x", expand=True, padx=(0, 4))
    c_skew.pack(side="left", fill="x", expand=True, padx=(4, 0))

    box2.pack(fill="both", expand=True, padx=8, pady=6)
    for b in (box3, box4, box5):
        b.pack(fill="both", expand=True, padx=8, pady=8)

    def refresh_tiers() -> None:
        box2.delete("1.0", "end")
        box2.insert("1.0", json.dumps({k: v.get("tier2_forensics") for k, v in latest.items()}, indent=2))
        _draw_sparkline(c_rtt, rtt_history, "Handshake RTT p50 (ms)", "#2563eb")
        _draw_sparkline(c_skew, skew_history, "Clock Skew (s)", "#059669")
        rcpt = build_capsule_receipt(cap_box.get("1.0", "end"), latest or None)
        drift = compare_polls_ram(history)
        box3.delete("1.0", "end")
        box3.insert("1.0", json.dumps({"receipt": rcpt, "poll_drift": drift}, indent=2))
        conf_txt = "\n".join(build_conf_snippet(k, latest.get(k), profile_var.get()) for k in CHAINS)
        warnings = audit_conf_text(conf_txt)
        if warnings:
            conf_txt += "\n# AUDIT WARNINGS:\n" + "\n".join(f"# - {w}" for w in warnings) + "\n"
        conf_txt += "\n# DECENTRALIZED ONBOARDING PRE-FLIGHT CHECKLIST:\n" + "\n".join(f"# {c}" for c in ONBOARDING_CHECKLIST) + "\n"
        box4.delete("1.0", "end")
        box4.insert("1.0", conf_txt)
        card = build_doctor_card(latest, redact_ips=redact_var.get(), history_count=len(history))
        matrix_lines = ["\nProof Boundaries (Educator / Researcher Matrix)"]
        for item in PROOF_MATRIX:
            matrix_lines.append(f"- {item['claim']} ({item['tier']}): Proves {item['proves']} | Caveat: {item['does_not_prove']}")
        box5.delete("1.0", "end")
        box5.insert("1.0", card + "\n".join(matrix_lines) + "\n")

        b_h = ((latest.get("BCC") or {}).get("best") or {}).get("height")
        x_h = ((latest.get("BCCX") or {}).get("best") or {}).get("height")
        b_q = (((latest.get("BCC") or {}).get("tier2_forensics") or {}).get("quorum") or {}).get("score_0_100", 0)
        x_q = (((latest.get("BCCX") or {}).get("tier2_forensics") or {}).get("quorum") or {}).get("score_0_100", 0)
        parity_var.set(f"BCC h={b_h} q={b_q} | BCCX h={x_h} q={x_q}")

    conn_var = tk.StringVar(value=str(DEFAULT_CONNECT_TIMEOUT))
    ver_var = tk.StringVar(value=str(DEFAULT_VERSION_TIMEOUT))
    gos_var = tk.StringVar(value=str(DEFAULT_GOSSIP_TIMEOUT))
    top1 = tk.Frame(t1_tab)
    top1.pack(fill="x", padx=8, pady=(8, 2))
    for lbl, var in (("Connect (s):", conn_var), ("Version (s):", ver_var), ("Gossip (s):", gos_var), ("2nd-Hop Cap:", hop_var)):
        tk.Label(top1, text=lbl).pack(side="left")
        tk.Entry(top1, textvariable=var, width=5).pack(side="left", padx=(2, 8))
    btn1 = ttk.Button(top1, text="Run Multi-Vantage Probe", style="TierActive.TButton")
    btn_cancel = ttk.Button(top1, text="Cancel", state="disabled", command=lambda: stop_event.set())
    btn1.pack(side="left")
    btn_cancel.pack(side="left", padx=6)

    top1b = tk.Frame(t1_tab)
    top1b.pack(fill="x", padx=8, pady=(0, 6))
    tk.Label(top1b, text="Extra Seeds / Peers (comma-separated, opt-in):").pack(side="left")
    tk.Entry(top1b, textvariable=extra_vantage_var, width=56).pack(side="left", padx=6)

    box1.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def run_probe() -> None:
        stop_event.clear()
        btn1.configure(state="disabled")
        btn_cancel.configure(state="normal")
        status_var.set("MODE: SOCKET ARMED (Tier 1+ Probe Running)")
        try:
            ct, vt, gt = float(conn_var.get()), float(ver_var.get()), float(gos_var.get())
            hc = max(0, min(12, int(hop_var.get())))
        except ValueError:
            ct, vt, gt, hc = DEFAULT_CONNECT_TIMEOUT, DEFAULT_VERSION_TIMEOUT, DEFAULT_GOSSIP_TIMEOUT, 0
        extras = [extra_vantage_var.get().strip()] if extra_vantage_var.get().strip() else None

        def work() -> None:
            data = {k: probe_chain(k, ct, vt, gt, stop_event, hop_cap=hc, extra_vantages=extras) for k in CHAINS}
            def finish() -> None:
                latest.clear()
                latest.update(data)
                history.append({"ts": utc_now(), "heights": {k: (v.get("best") or {}).get("height") for k, v in data.items()}})
                rtt_p = (((data.get("BCC") or {}).get("tier2_forensics") or {}).get("rtt_p50_ms"))
                if isinstance(rtt_p, (int, float)):
                    rtt_history.append(float(rtt_p))
                sk_rng = (((data.get("BCC") or {}).get("tier2_forensics") or {}).get("clock_skew_range_sec"))
                if isinstance(sk_rng, list) and sk_rng:
                    skew_history.append(float(sk_rng[0]))
                box1.delete("1.0", "end")
                box1.insert("1.0", json.dumps(data, indent=2))
                refresh_tiers()
                btn1.configure(state="normal")
                btn_cancel.configure(state="disabled")
                status_var.set("MODE: AIR-GAPPED (Probe Complete)")
            root.after(0, finish)

        threading.Thread(target=work, daemon=True).start()

    btn1.configure(command=run_probe)

    top2 = tk.Frame(t2_tab)
    top2.pack(fill="x", padx=8, pady=(0, 6))
    hex_var = tk.StringVar()
    tk.Label(top2, text="Hex:").pack(side="left")
    tk.Entry(top2, textvariable=hex_var, width=72).pack(side="left", padx=6)
    def dissect_ui() -> None:
        res = dissect_p2p_frame_hex(hex_var.get())
        box2.insert("1.0", json.dumps({"frame_dissection": res}, indent=2) + "\n\n")
    def spv_ui() -> None:
        res = verify_headers_spv_hex(hex_var.get())
        box2.insert("1.0", json.dumps({"spv_header_check": res}, indent=2) + "\n\n")
    ttk.Button(top2, text="Decode Frame", command=dissect_ui).pack(side="left", padx=2)
    ttk.Button(top2, text="Verify Headers (SPV)", command=spv_ui).pack(side="left", padx=2)

    top3 = tk.Frame(t3_tab)
    top3.pack(fill="x", padx=8, pady=(8, 0))
    secret_var = tk.StringVar()
    ed_pub_var = tk.StringVar()
    ed_sig_var = tk.StringVar()

    def export_receipt_ui() -> None:
        f = filedialog.asksaveasfilename(title="Export receipt JSON", defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if f:
            rcpt = build_capsule_receipt(cap_box.get("1.0", "end"), latest or None)
            Path(f).write_text(json.dumps(rcpt, indent=2) + "\n", encoding="utf-8")
            messagebox.showinfo("Exported", "Receipt JSON exported.")

    def export_bundle_ui() -> None:
        f = filedialog.asksaveasfilename(title="Export deterministic verification bundle", defaultextension=".zip", filetypes=[("ZIP files", "*.zip")])
        if f:
            b_bytes, root_sha = build_deterministic_bundle_bytes(cap_box.get("1.0", "end"), latest or None, redact_ips=redact_var.get(), history_count=len(history))
            Path(f).write_bytes(b_bytes)
            box3.insert("1.0", json.dumps({"bundle_exported": f, "root_sha256": root_sha}, indent=2) + "\n\n")
            messagebox.showinfo("Bundle Exported", f"Root SHA-256:\n{root_sha}")

    def sign_ui() -> None:
        if not secret_var.get().strip():
            messagebox.showinfo("Secret Needed", "Enter a shared secret phrase for HMAC-SHA256 attestation.")
            return
        res = sign_capsule_hmac(cap_box.get("1.0", "end"), secret_var.get().strip())
        box3.insert("1.0", json.dumps({"hmac_attestation": res}, indent=2) + "\n\n")

    def verify_ed_ui() -> None:
        res = verify_capsule_ed25519(cap_box.get("1.0", "end"), ed_pub_var.get(), ed_sig_var.get())
        box3.insert("1.0", json.dumps({"ed25519_verification": res}, indent=2) + "\n\n")

    ttk.Button(top3, text="Export Receipt JSON", command=export_receipt_ui).pack(side="left", padx=3)
    ttk.Button(top3, text="Export Bundle (.zip)", command=export_bundle_ui).pack(side="left", padx=3)
    tk.Label(top3, text="HMAC:").pack(side="left", padx=(6, 2))
    tk.Entry(top3, textvariable=secret_var, show="*", width=14).pack(side="left", padx=2)
    ttk.Button(top3, text="Sign HMAC", command=sign_ui).pack(side="left", padx=2)
    tk.Label(top3, text="Ed25519 Pub:").pack(side="left", padx=(6, 2))
    tk.Entry(top3, textvariable=ed_pub_var, width=14).pack(side="left", padx=2)
    tk.Label(top3, text="Sig:").pack(side="left", padx=(4, 2))
    tk.Entry(top3, textvariable=ed_sig_var, width=14).pack(side="left", padx=2)
    ttk.Button(top3, text="Verify Ed25519", command=verify_ed_ui).pack(side="left", padx=2)

    top4 = tk.Frame(t4_tab)
    top4.pack(fill="x", padx=8, pady=(8, 0))
    pin_var = tk.StringVar()
    tk.Label(top4, text="Profile:").pack(side="left")
    ttk.Combobox(top4, textvariable=profile_var, values=["safe_observer", "auto", "ipv6_primary", "ipv4_first"], width=16, state="readonly").pack(side="left", padx=6)
    ttk.Button(top4, text="Rebuild Preview", command=refresh_tiers).pack(side="left", padx=4)
    ttk.Button(top4, text="Copy .conf", command=lambda: (root.clipboard_clear(), root.clipboard_append(box4.get("1.0", "end")), messagebox.showinfo("Copied", ".conf preview copied."))).pack(side="left", padx=4)

    def load_registry_ui() -> None:
        f = filedialog.askopenfilename(title="Load chain registry JSON", filetypes=[("JSON files", "*.json"), ("All files", "*.*")])
        if f:
            res_reg = load_chain_registry_json(Path(f).read_text(encoding="utf-8"), pin_var.get().strip() or None)
            box4.insert("1.0", f"# Registry load: {json.dumps(res_reg)}\n\n")
            refresh_tiers()

    def export_registry_ui() -> None:
        f = filedialog.asksaveasfilename(title="Export chain registry JSON", defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if f:
            Path(f).write_text(export_chain_registry_json() + "\n", encoding="utf-8")
            messagebox.showinfo("Exported", "Chain registry JSON exported.")

    tk.Label(top4, text="Pin SHA-256:").pack(side="left", padx=(8, 2))
    tk.Entry(top4, textvariable=pin_var, width=22).pack(side="left", padx=2)
    ttk.Button(top4, text="Load Registry", command=load_registry_ui).pack(side="left", padx=2)
    ttk.Button(top4, text="Export Registry", command=export_registry_ui).pack(side="left", padx=2)

    top5 = tk.Frame(t5_tab)
    top5.pack(fill="x", padx=8, pady=(8, 0))
    ttk.Checkbutton(top5, text="Redact IPs (default safe)", variable=redact_var, command=refresh_tiers).pack(side="left")
    ttk.Button(top5, text="Copy Doctor Card", command=lambda: (root.clipboard_clear(), root.clipboard_append(box5.get("1.0", "end")), messagebox.showinfo("Copied", "Doctor Card copied."))).pack(side="left", padx=8)

    refresh_tiers()
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
