#!/usr/bin/env python3
"""
chainConnect.network - bitconnectGateway Peer-To-Peer Verifier
Watch-only desktop peer checker for BitConnect BCC and BitConnectX BCCX.
Performs explicit user-triggered outbound TCP handshakes (version/verack/getaddr)
with zero RPC, zero wallet file access, zero disk persistence, and bounded RAM state.
"""

from __future__ import annotations

import hashlib
import ipaddress
import math
import platform
import random
import socket
import struct
import sys
import threading
import time
import tkinter as tk
import webbrowser
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from tkinter import ttk

APP_TITLE = "chainConnect.network - bitconnectGateway Peer-To-Peer Verifier"
REPO_URL = "https://github.com/ThebCC/chainConnect.network"
DEFAULT_SEEDS = "chainconnect.network, 198.211.115.116, 159.65.9.178"
SEED_HOST = "chainconnect.network"
ICON_PNG_NAME = "chainconnect.png"
ICON_ICO_NAME = "chainconnect.ico"

WINDOW_W = 800
WINDOW_H = 640

PALETTE = {
    "bg": "#121212",
    "surface": "#191919",
    "surface_alt": "#222222",
    "panel_hdr": "#292929",
    "border": "#383A39",
    "border_soft": "#4c4c4c",
    "text": "#f4f4f5",
    "muted": "#bdbdbd",
    "orange": "#F28500",
    "orange_hover": "#d97400",
    "orange_ink": "#121212",
    "mint": "#1CE5B4",
    "charcoal": "#383A39",
    "charcoal_hover": "#4e4e4e",
    "select_bg": "#3b2b1a",
    "good_bar": "#1CE5B4",
    "warn_bar": "#F28500",
    "bad_bar": "#c92a2a",
    "fallback_tag": "#7cc6fe",
    "dead_tag": "#8c8f94",
}

TARGETS = [
    {"port": 9239, "magic": "325e6f86", "protocol_version": 60013, "chain": "BitConnect BCC", "tag": "BCC"},
    {"port": 33089, "magic": "b8087209", "protocol_version": 60013, "chain": "BitConnectX BCCX", "tag": "BCCX"},
]
TARGET_PORTS = {t["port"] for t in TARGETS}

EMERGENCY_FALLBACK_SEEDS = [
    ("chainconnect.network", 9239, "325e6f86", 60013),
    ("chainconnect.network", 33089, "b8087209", 60013),
    ("198.211.115.116", 9239, "325e6f86", 60013),
    ("159.65.9.178", 33089, "b8087209", 60013),
    ("198.211.115.116", 33089, "b8087209", 60013),
    ("159.65.9.178", 9239, "325e6f86", 60013),
]

MINIMUM_LIVE_PEERS = 2
MINIMUM_UNIQUE_LIVE_PREFIXES = 2
MAXIMUM_HEIGHT_SPREAD = 500
MAXIMUM_CLOCK_SKEW_SECONDS = 7200
DEFAULT_WORKERS = 6
MAXIMUM_WORKERS = 16
MAXIMUM_HOPS = 6
MAXIMUM_PEERS = 256
PACE_MINIMUM_SECONDS = 0.08
PACE_MAXIMUM_SECONDS = 0.24
JITTER_SAMPLES = 3
MAXIMUM_PER_PREFIX_QUEUE = 3
MAXIMUM_PER_CLUSTER_QUEUE = 6
MAXIMUM_ADDR_PER_PEER = 64
ANCHOR_EXPIRY_RUNS = 5
MAX_HISTORY_RUNS = 5

IDLE_INSPECTOR_TEXT = (
    "Hops (zero to six, default two): referral steps to walk  |  "
    "Peers (one to two hundred fifty-six, default thirty-two): checks per run  |  "
    "Workers (one to sixteen, default six): parallel checks  |  "
    "Click a peer for details, double-click or right-click to copy."
)
IDLE_HOVER_TEXT = (
    "Hover over any control, list, or button for a plain-English explanation. "
    "Click the emblem and title to open the project page on GitHub."
)


def _resource_path(filename: str) -> tuple[Path, bool]:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    candidate = base / filename
    if candidate.exists():
        return candidate, True
    cwd_candidate = Path.cwd() / filename
    if cwd_candidate.exists():
        return cwd_candidate, True
    return candidate, False


def _double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def _read_compact_size(buffer: bytes, offset: int = 0) -> tuple[int | None, int]:
    if offset >= len(buffer):
        return None, offset
    first = buffer[offset]
    if first < 253:
        return first, offset + 1
    if first == 0xFD and offset + 3 <= len(buffer):
        return struct.unpack("<H", buffer[offset + 1 : offset + 3])[0], offset + 3
    if first == 0xFE and offset + 5 <= len(buffer):
        return struct.unpack("<I", buffer[offset + 1 : offset + 5])[0], offset + 5
    if first == 0xFF and offset + 9 <= len(buffer):
        return struct.unpack("<Q", buffer[offset + 1 : offset + 9])[0], offset + 9
    return None, offset


def _network_prefix(ip_text: str) -> str | None:
    try:
        address = ipaddress.ip_address(ip_text)
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if (
        address.is_loopback
        or address.is_private
        or address.is_link_local
        or address.is_multicast
        or address.is_unspecified
        or address.is_reserved
    ):
        return None
    if isinstance(address, ipaddress.IPv4Address):
        return str(ipaddress.ip_network(f"{address}/24", strict=False))
    return str(ipaddress.ip_network(f"{address}/48", strict=False))


def _cluster_key(ip_text: str) -> str:
    try:
        address = ipaddress.ip_address(ip_text)
    except ValueError:
        return "unknown"
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if isinstance(address, ipaddress.IPv4Address):
        return str(ipaddress.ip_network(f"{address}/16", strict=False))
    return str(ipaddress.ip_network(f"{address}/32", strict=False))


def _chain_for_port(port: int) -> str:
    for target in TARGETS:
        if target["port"] == port:
            return target["chain"]
    return f"Port {port}"


def _tag_for_port(port: int) -> str:
    for target in TARGETS:
        if target["port"] == port:
            return target["tag"]
    return "BCC"


def format_addnode(ip_address: str, tag: str | None = None) -> str:
    cleaned = ip_address.strip()
    base = f"addnode=[{cleaned}]" if (":" in cleaned and not cleaned.startswith("[")) else f"addnode={cleaned}"
    return f"{base}  # {tag}" if tag else base


def _parse_address_entries(body: bytes, default_port: int, current_timestamp: int) -> tuple[list[tuple[str, int, int]], int]:
    if len(body) < 1:
        return [], 0
    count, offset = _read_compact_size(body, 0)
    if count is None or count == 0:
        return [], 0
    entry_size = 30
    available = max(0, (len(body) - offset) // entry_size)
    entries: list[tuple[str, int, int]] = []
    rejected_bogus = 0
    position = offset
    maximum_future_timestamp = min(4922848000, current_timestamp + 86400)
    minimum_valid_timestamp = 1420070400
    limit = min(int(count), available, MAXIMUM_ADDR_PER_PEER * 2)
    for _ in range(limit):
        timestamp = struct.unpack("<I", body[position : position + 4])[0]
        raw_ip = body[position + 12 : position + 28]
        raw_port = struct.unpack(">H", body[position + 28 : position + 30])[0]
        port = raw_port if raw_port in TARGET_PORTS else default_port
        if raw_ip.startswith(b"\x00" * 10 + b"\xff\xff"):
            ip_text = socket.inet_ntoa(raw_ip[12:16])
        else:
            ip_text = socket.inet_ntop(socket.AF_INET6, raw_ip)
        if not _network_prefix(ip_text) or not (minimum_valid_timestamp <= timestamp <= maximum_future_timestamp):
            rejected_bogus += 1
        else:
            entries.append((ip_text, port, timestamp))
        position += entry_size
    return entries[:MAXIMUM_ADDR_PER_PEER], rejected_bogus


def _parse_seeds(raw_text: str) -> list[tuple[str, int | None]]:
    seeds: list[tuple[str, int | None]] = []
    for part in raw_text.replace("\n", ",").split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        if cleaned.startswith("[") and "]:" in cleaned:
            host, port_text = cleaned[1:].split("]:", 1)
            seeds.append((host.strip(), int(port_text) if port_text.isdigit() else None))
        elif cleaned.count(":") == 1 and not cleaned.startswith("["):
            host, port_text = cleaned.split(":", 1)
            seeds.append((host.strip(), int(port_text) if port_text.isdigit() else None))
        else:
            seeds.append((cleaned, None))
    return seeds


def _filter_skew_outliers(skews: list[int]) -> list[int]:
    if len(skews) <= 2:
        return skews
    ordered = sorted(skews)
    median = ordered[len(ordered) // 2]
    sane = [s for s in ordered if abs(s - median) <= 86400]
    return sane or ordered


class SessionMeshMemory:
    """Thread-safe in-memory session history, port affinity, and expiring anchors."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.runs = 0
        self.ip_runs: dict[str, int] = {}
        self.ip_hits: dict[str, int] = {}
        self.ip_ports: dict[str, set[int]] = {}
        self.explored_prefixes: set[str] = set()
        self.prefix_reset_counts: dict[str, int] = {}
        self.verified_anchors: dict[tuple[str, int, str, int], int] = {}
        self.run_history: deque[str] = deque(maxlen=MAX_HISTORY_RUNS)
        self.health_states: deque[str] = deque(maxlen=MAX_HISTORY_RUNS)
        self.last_snapshot: dict | None = None
        self.last_chain_tips: dict[str, int | None] = {"BitConnect BCC": None, "BitConnectX BCCX": None}

    def record_probe(self, record: dict, magic_hex: str, protocol_version: int) -> None:
        ip_text = record["ip"]
        prefix = _network_prefix(ip_text)
        with self.lock:
            self.ip_runs[ip_text] = self.ip_runs.get(ip_text, 0) + 1
            if prefix:
                self.explored_prefixes.add(prefix)
            if record["instant_reset"] and prefix:
                self.prefix_reset_counts[prefix] = self.prefix_reset_counts.get(prefix, 0) + 1
            if record["live"]:
                self.ip_hits[ip_text] = self.ip_hits.get(ip_text, 0) + 1
                self.ip_ports.setdefault(ip_text, set()).add(record["port"])
                if record["confirmed_live"] and not record["instant_reset"]:
                    self.verified_anchors[(ip_text, record["port"], magic_hex, protocol_version)] = self.runs
            self.expire_old_anchors()

    def expire_old_anchors(self) -> None:
        cutoff = self.runs - ANCHOR_EXPIRY_RUNS
        stale_keys = [
            k for k, last_run in self.verified_anchors.items()
            if last_run < cutoff or last_run > self.runs
        ]
        for key in stale_keys:
            del self.verified_anchors[key]


SESSION_MEMORY = SessionMeshMemory()
