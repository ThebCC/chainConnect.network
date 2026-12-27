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


def _apply_window_icon(root: tk.Tk) -> None:
    png_path, png_ok = _resource_path(ICON_PNG_NAME)
    ico_path, ico_ok = _resource_path(ICON_ICO_NAME)
    try:
        if platform.system() == "Windows" and ico_ok and ico_path.stat().st_size > 0:
            root.iconbitmap(default=str(ico_path))
            return
    except Exception:
        pass
    try:
        if png_ok:
            image = tk.PhotoImage(file=str(png_path))
            root.iconphoto(True, image)
            root._icon_image = image
    except Exception:
        pass


def _load_brand_emblem(target_size: int = 44) -> tk.PhotoImage | None:
    png_path, png_ok = _resource_path(ICON_PNG_NAME)
    if not png_ok:
        return None
    try:
        raw_img = tk.PhotoImage(file=str(png_path))
        largest = max(1, raw_img.width(), raw_img.height())
        if largest > target_size:
            scale = max(1, round(largest / target_size))
            return raw_img.subsample(scale, scale)
        if largest < target_size and target_size // largest >= 2:
            zoom = min(3, target_size // largest)
            return raw_img.zoom(zoom, zoom)
        return raw_img
    except Exception:
        return None


def _apply_theme(root: tk.Tk) -> None:
    root.configure(bg=PALETTE["bg"])
    is_win = platform.system() == "Windows"
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    chrome_font = ("Segoe UI", 9, "bold italic") if is_win else ("Ubuntu", 9, "bold italic")
    inspector_font = ("Segoe UI", 8, "bold italic") if is_win else ("Ubuntu", 8, "bold italic")
    mono_font = ("Consolas", 9) if is_win else ("IBM Plex Mono", 9)
    history_font = ("Consolas", 8) if is_win else ("IBM Plex Mono", 8)

    style.configure(
        ".",
        background=PALETTE["bg"],
        foreground=PALETTE["text"],
        troughcolor=PALETTE["surface"],
        bordercolor=PALETTE["border"],
        darkcolor=PALETTE["surface"],
        lightcolor=PALETTE["panel_hdr"],
        selectbackground=PALETTE["select_bg"],
        selectforeground=PALETTE["text"],
    )
    style.configure("App.TFrame", background=PALETTE["bg"])
    style.configure("Card.TFrame", background=PALETTE["surface"])
    style.configure("BrandHeader.TFrame", background=PALETTE["bg"])
    style.configure(
        "BrandTitle.TLabel",
        background=PALETTE["bg"],
        foreground=PALETTE["orange"],
        font=("Segoe UI", 13, "bold italic") if is_win else ("Ubuntu", 13, "bold italic"),
    )
    style.configure("App.TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], font=chrome_font)
    style.configure(
        "Status.TLabel",
        background=PALETTE["panel_hdr"],
        foreground=PALETTE["mint"],
        font=chrome_font,
        padding=(8, 4),
    )
    style.configure(
        "Inspector.TLabel",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["muted"],
        font=inspector_font,
        padding=(8, 3),
    )
    style.configure(
        "HoverReadout.TLabel",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        font=inspector_font,
        padding=(8, 3),
    )
    style.configure(
        "UnifiedHeader.TLabel",
        background=PALETTE["panel_hdr"],
        foreground=PALETTE["text"],
        font=chrome_font,
        padding=(6, 4),
    )
    style.configure(
        "HistoryHeader.TLabel",
        background=PALETTE["panel_hdr"],
        foreground=PALETTE["text"],
        font=chrome_font,
        padding=(6, 3),
    )
    style.configure(
        "App.TEntry",
        fieldbackground=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        insertcolor=PALETTE["orange"],
        bordercolor=PALETTE["border_soft"],
        lightcolor=PALETTE["orange"],
        darkcolor=PALETTE["border"],
        font=mono_font,
        padding=(4, 2),
    )
    style.map(
        "App.TEntry",
        fieldbackground=[("focus", "#262626"), ("readonly", PALETTE["surface"])],
        bordercolor=[("focus", PALETTE["orange"])],
    )
    for bar_name in ("Dark.Vertical.TScrollbar", "Dark.Horizontal.TScrollbar"):
        style.configure(
            bar_name,
            background=PALETTE["panel_hdr"],
            troughcolor=PALETTE["surface_alt"],
            bordercolor=PALETTE["border"],
            arrowcolor=PALETTE["muted"],
            darkcolor=PALETTE["panel_hdr"],
            lightcolor=PALETTE["border_soft"],
        )
        style.map(
            bar_name,
            background=[("active", PALETTE["orange"]), ("pressed", PALETTE["orange_hover"])],
        )
    style.configure(
        "Primary.TButton",
        background=PALETTE["orange"],
        foreground=PALETTE["orange_ink"],
        bordercolor=PALETTE["orange_hover"],
        font=chrome_font,
        padding=(8, 6),
    )
    style.map(
        "Primary.TButton",
        background=[("active", PALETTE["orange_hover"]), ("disabled", "#292929")],
        foreground=[("disabled", "#777777")],
    )
    style.configure(
        "Stop.TButton",
        background=PALETTE["charcoal"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border_soft"],
        font=chrome_font,
        padding=(8, 6),
    )
    style.map(
        "Stop.TButton",
        background=[("active", PALETTE["charcoal_hover"]), ("disabled", "#292929")],
        foreground=[("disabled", "#777777")],
    )
    style.configure(
        "Secondary.TButton",
        background=PALETTE["surface_alt"],
        foreground=PALETTE["text"],
        bordercolor=PALETTE["border"],
        font=chrome_font,
        padding=(8, 6),
    )
    style.map(
        "Secondary.TButton",
        background=[("active", "#333333"), ("disabled", "#222222")],
        foreground=[("disabled", "#777777")],
    )
    root._mono_font = mono_font
    root._history_font = history_font


def _double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def _encode_variable_string(text: str) -> bytes:
    raw = text.encode("utf-8")
    if len(raw) < 253:
        return bytes([len(raw)]) + raw
    return b"\xfd" + struct.pack("<H", len(raw)) + raw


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


def _build_p2p_message(magic_hex: str, command: str, payload: bytes) -> bytes:
    magic = bytes.fromhex(magic_hex)
    checksum = _double_sha256(payload)[:4]
    return (
        magic
        + command.encode("ascii").ljust(12, b"\x00")
        + struct.pack("<I", len(payload))
        + checksum
        + payload
    )


def _receive_exact(sock: socket.socket, expected_length: int) -> tuple[bytes, bool]:
    buffer = bytearray()
    partial_or_closed = False
    while len(buffer) < expected_length:
        chunk = sock.recv(expected_length - len(buffer))
        if not chunk:
            partial_or_closed = True
            break
        buffer.extend(chunk)
    return bytes(buffer), partial_or_closed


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


def _config_action_for_ports(ports: list[int]) -> str:
    has_bcc = 9239 in ports
    has_bccx = 33089 in ports
    if has_bcc and has_bccx:
        return "Add to bitconnect.conf and bitconnectx.conf (both networks)"
    if has_bccx:
        return "Add to bitconnectx.conf (BitConnectX BCCX, port 33089)"
    return "Add to bitconnect.conf (BitConnect BCC, port 9239)"


def format_addnode(ip_address: str, tag: str | None = None) -> str:
    cleaned = ip_address.strip()
    base = f"addnode=[{cleaned}]" if (":" in cleaned and not cleaned.startswith("[")) else f"addnode={cleaned}"
    return f"{base}  # {tag}" if tag else base


def _check_local_vantage() -> dict[str, bool]:
    vantage = {"ipv4_socket": False, "ipv6_socket": False}
    for family, key in ((socket.AF_INET, "ipv4_socket"), (socket.AF_INET6, "ipv6_socket")):
        try:
            with socket.socket(family, socket.SOCK_STREAM):
                vantage[key] = True
        except OSError:
            vantage[key] = False
    return vantage


def _compute_run_diff(prev_snapshot: dict | None, curr_snapshot: dict) -> dict:
    if not prev_snapshot:
        return {
            "new_prefixes": len(curr_snapshot["prefixes"]),
            "retained_live": 0,
            "dropped_live": 0,
            "height_delta": 0,
        }
    prev_prefixes = set(prev_snapshot["prefixes"])
    curr_prefixes = set(curr_snapshot["prefixes"])
    prev_live = set(prev_snapshot["live_ips"])
    curr_live = set(curr_snapshot["live_ips"])
    prev_tip = prev_snapshot.get("consensus_tip")
    curr_tip = curr_snapshot.get("consensus_tip")
    height_delta = (
        (curr_tip - prev_tip)
        if (isinstance(prev_tip, int) and isinstance(curr_tip, int))
        else 0
    )
    return {
        "new_prefixes": len(curr_prefixes - prev_prefixes),
        "retained_live": len(prev_live & curr_live),
        "dropped_live": len(prev_live - curr_live),
        "height_delta": height_delta,
    }


def _parse_version_metadata(body: bytes) -> tuple[int | None, str, int | None, int | None]:
    if len(body) < 85:
        return None, "unknown", None, None
    services = struct.unpack("<Q", body[4:12])[0]
    timestamp = struct.unpack("<q", body[12:20])[0]
    agent_length, agent_offset = _read_compact_size(body, 80)
    user_agent = "unknown"
    height = None
    if agent_length is not None and len(body) >= agent_offset + agent_length + 4:
        raw_agent = body[agent_offset : agent_offset + agent_length]
        user_agent = raw_agent.decode("utf-8", errors="replace").strip() or "unknown"
        height = struct.unpack("<i", body[agent_offset + agent_length : agent_offset + agent_length + 4])[0]
    return services, user_agent, height, timestamp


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


def _resolve_dual_stack(
    host: str,
    port: int,
    vantage: dict[str, bool] | None = None,
    failed_hosts: set[str] | None = None,
) -> list[str]:
    addresses: list[str] = []
    seen: set[str] = set()
    v = vantage or {"ipv4_socket": True, "ipv6_socket": True}
    families = [fam for fam, key in ((socket.AF_INET, "ipv4_socket"), (socket.AF_INET6, "ipv6_socket")) if v.get(key, True)]
    resolved_any = False
    for family in families:
        try:
            for _, _, _, _, socket_address in socket.getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM):
                resolved_any = True
                ip_text = socket_address[0]
                if _network_prefix(ip_text) and ip_text not in seen:
                    seen.add(ip_text)
                    addresses.append(ip_text)
        except OSError:
            pass
    if not resolved_any and failed_hosts is not None:
        failed_hosts.add(host)
    return addresses


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * percentile
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def estimate_search_seconds(
    maximum_hops: int,
    maximum_peers: int,
    timeout_seconds: float = 3.2,
    workers: int = DEFAULT_WORKERS,
) -> float:
    estimated_peers = min(maximum_peers, max(2, (1 + maximum_hops) * 4))
    batches = max(1.0, estimated_peers / max(1, workers))
    average_pace = (PACE_MINIMUM_SECONDS + PACE_MAXIMUM_SECONDS) * 0.5
    return round(batches * (timeout_seconds * 0.45 + average_pace), 1)


def _single_handshake(
    ip_text: str,
    port: int,
    magic_hex: str,
    protocol_version: int,
    timeout_seconds: float,
    stop_event: threading.Event | None = None,
    fetch_addresses: bool = True,
) -> dict:
    family = socket.AF_INET6 if ":" in ip_text else socket.AF_INET
    target = (ip_text, port, 0, 0) if family == socket.AF_INET6 else (ip_text, port)
    record = {
        "ok": False,
        "connect_milliseconds": None,
        "handshake_milliseconds": None,
        "height": None,
        "clock_skew_seconds": None,
        "peer_timestamp": None,
        "user_agent": "unknown",
        "services": 0,
        "failure_mode": "none",
        "partial_reads": 0,
        "closed_before_verification": 0,
        "bad_checksums": 0,
        "unexpected_commands": 0,
        "rejected_bogus_addr": 0,
        "addr_empty": True,
        "instant_reset": False,
        "discovered_peers": [],
    }
    if stop_event and stop_event.is_set():
        return record
    started = time.monotonic()
    try:
        sock = socket.socket(family, socket.SOCK_STREAM)
        sock.settimeout(timeout_seconds)
        try:
            sock.connect(target)
        except TimeoutError:
            sock.close()
            record["failure_mode"] = "connect_timeout"
            record["closed_before_verification"] += 1
            return record
        except ConnectionResetError:
            sock.close()
            record["failure_mode"] = "reset_by_peer"
            record["instant_reset"] = (time.monotonic() - started) < 0.05
            record["closed_before_verification"] += 1
            return record
        except OSError:
            sock.close()
            record["failure_mode"] = "connect_error"
            record["closed_before_verification"] += 1
            return record

        with sock:
            connected = time.monotonic()
            record["connect_milliseconds"] = (connected - started) * 1000.0
            if record["connect_milliseconds"] < 0.25:
                record["instant_reset"] = True

            now = int(time.time())
            ip_bytes = (
                socket.inet_pton(socket.AF_INET6, ip_text)
                if family == socket.AF_INET6
                else (b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip_text))
            )
            payload = (
                struct.pack("<iQq", protocol_version, 1, now)
                + struct.pack("<Q", 1) + ip_bytes + struct.pack(">H", port)
                + struct.pack("<Q", 1) + b"\x00" * 16 + struct.pack(">H", 0)
                + struct.pack("<Q", int(time.monotonic_ns()) & 0xFFFFFFFFFFFFFFFF)
                + _encode_variable_string("/chainConnect/")
                + struct.pack("<i", 0)
                + b"\x01"
            )
            sock.sendall(_build_p2p_message(magic_hex, "version", payload))
            header, header_closed = _receive_exact(sock, 24)
            if header_closed or len(header) < 24:
                record["partial_reads"] += 1
                record["closed_before_verification"] += 1
                record["failure_mode"] = "eof_before_verack"
                return record
            received_magic = header[:4].hex()
            command = header[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
            length = struct.unpack("<I", header[16:20])[0]
            received_checksum = header[20:24]
            body, body_closed = _receive_exact(sock, min(length, 131072))
            if body_closed or len(body) != length:
                record["partial_reads"] += 1
                record["closed_before_verification"] += 1
                record["failure_mode"] = "eof_before_verack"
                return record
            if _double_sha256(body)[:4] != received_checksum:
                record["bad_checksums"] += 1
                if record["failure_mode"] == "none":
                    record["failure_mode"] = "checksum_mismatch"
            if received_magic != magic_hex.lower() or command != "version" or len(body) < 85:
                record["unexpected_commands"] += 1
                record["closed_before_verification"] += 1
                record["failure_mode"] = "unexpected_command"
                return record

            services, user_agent, height, peer_timestamp = _parse_version_metadata(body)
            record["services"] = services or 0
            record["user_agent"] = user_agent
            record["handshake_milliseconds"] = (time.monotonic() - connected) * 1000.0
            if peer_timestamp is not None:
                record["peer_timestamp"] = peer_timestamp
                record["clock_skew_seconds"] = int(peer_timestamp - now)
            if height is not None:
                record["height"] = height
                record["ok"] = True

            sock.sendall(_build_p2p_message(magic_hex, "verack", b""))
            if not fetch_addresses:
                return record

            sock.sendall(_build_p2p_message(magic_hex, "getaddr", b""))
            deadline = time.monotonic() + min(timeout_seconds + (0.6 if family == socket.AF_INET6 else 0.0), 3.1)
            for _ in range(6):
                if stop_event and stop_event.is_set():
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                sock.settimeout(remaining)
                gossip_header, gossip_header_closed = _receive_exact(sock, 24)
                if gossip_header_closed or len(gossip_header) < 24:
                    record["partial_reads"] += 1
                    break
                gossip_command = gossip_header[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
                gossip_length = struct.unpack("<I", gossip_header[16:20])[0]
                gossip_checksum = gossip_header[20:24]
                gossip_body, gossip_body_closed = _receive_exact(sock, min(gossip_length, 262144))
                if gossip_body_closed or len(gossip_body) != gossip_length:
                    record["partial_reads"] += 1
                    break
                if _double_sha256(gossip_body)[:4] != gossip_checksum:
                    record["bad_checksums"] += 1
                if gossip_command == "addr" and gossip_body:
                    entries, rejected = _parse_address_entries(gossip_body, port, now)
                    record["discovered_peers"].extend(entries)
                    record["rejected_bogus_addr"] += rejected
                    if entries:
                        record["addr_empty"] = False
                elif gossip_command not in ("verack", "ping", "pong", "sendheaders", "addr"):
                    record["unexpected_commands"] += 1
    except ConnectionResetError:
        record["failure_mode"] = "reset_by_peer"
        record["instant_reset"] = (time.monotonic() - started) < 0.05
        record["closed_before_verification"] += 1
    except OSError:
        record["failure_mode"] = "socket_error"
        record["closed_before_verification"] += 1
    return record


def _probe_peer_samples(
    ip_text: str,
    port: int,
    magic_hex: str,
    protocol_version: int,
    timeout_seconds: float,
    samples_count: int,
    stop_event: threading.Event | None = None,
) -> dict:
    samples: list[dict] = []
    for index in range(max(1, samples_count)):
        if stop_event and stop_event.is_set():
            break
        sample = _single_handshake(
            ip_text,
            port,
            magic_hex,
            protocol_version,
            timeout_seconds,
            stop_event,
            fetch_addresses=(index == 0),
        )
        samples.append(sample)
        if index == 0 and not sample["ok"] and sample["partial_reads"] == 0 and sample["bad_checksums"] == 0:
            break
        if index + 1 < samples_count and not (stop_event and stop_event.is_set()):
            delay = random.uniform(0.18, 0.42)
            if stop_event:
                stop_event.wait(delay)
            else:
                time.sleep(delay)

    successful = [sample for sample in samples if sample["ok"]]
    connect_values = [
        sample["connect_milliseconds"]
        for sample in successful
        if isinstance(sample["connect_milliseconds"], (int, float))
    ]
    handshake_values = [
        sample["handshake_milliseconds"]
        for sample in successful
        if isinstance(sample["handshake_milliseconds"], (int, float))
    ]
    total_values = [connect + handshake for connect, handshake in zip(connect_values, handshake_values)]
    jitter_milliseconds = (
        round(max(0.0, _percentile(total_values, 0.95) - _percentile(total_values, 0.50)), 1)
        if total_values
        else None
    )
    heights = [sample["height"] for sample in successful if isinstance(sample["height"], int) and sample["height"] > 0]
    skews = [sample["clock_skew_seconds"] for sample in successful if isinstance(sample["clock_skew_seconds"], int)]
    timestamps = [sample["peer_timestamp"] for sample in successful if isinstance(sample["peer_timestamp"], int)]

    monotonic_drift = True
    if len(timestamps) >= 2:
        monotonic_drift = all(timestamps[i] >= timestamps[i - 1] for i in range(1, len(timestamps)))

    discovered_peers: list[tuple[str, int, int]] = []
    for sample in samples:
        discovered_peers.extend(sample["discovered_peers"])

    latest_sample = successful[-1] if successful else (samples[-1] if samples else {})
    return {
        "ip": ip_text,
        "port": port,
        "live": len(successful) >= 1,
        "confirmed_live": len(successful) >= 2,
        "connect_milliseconds": round(sum(connect_values) / len(connect_values), 1) if connect_values else None,
        "handshake_milliseconds": round(sum(handshake_values) / len(handshake_values), 1) if handshake_values else None,
        "jitter_milliseconds": jitter_milliseconds,
        "height": heights[-1] if heights else None,
        "clock_skew_seconds": skews[-1] if skews else None,
        "monotonic_drift": monotonic_drift,
        "user_agent": latest_sample.get("user_agent", "unknown"),
        "services": latest_sample.get("services", 0),
        "failure_mode": latest_sample.get("failure_mode", "none"),
        "partial_reads": sum(sample["partial_reads"] for sample in samples),
        "bad_checksums": sum(sample["bad_checksums"] for sample in samples),
        "instant_reset": any(sample["instant_reset"] for sample in samples),
        "discovered_peers": discovered_peers,
    }


def _consensus_height_info(heights: list[int]) -> tuple[int | None, int]:
    if not heights:
        return None, 0
    ordered = sorted(heights)
    median = ordered[len(ordered) // 2]
    band = max(1000, int(abs(median) * 0.05))
    inliers = [height for height in ordered if abs(height - median) <= band] or ordered
    tip = max(inliers)
    spread = (max(inliers) - min(inliers)) if len(inliers) >= 2 else 0
    return tip, spread


def _format_chain_height(chain_name: str, tip: int | None, prev_tip: int | None) -> str:
    if tip is None:
        return f"{chain_name}: none"
    if prev_tip is not None:
        delta = tip - prev_tip
        return f"{chain_name}: {tip} ({delta:+d})"
    return f"{chain_name}: {tip}"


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
            if len(self.ip_runs) > 4096:
                for old_ip in list(self.ip_runs.keys())[:1024]:
                    self.ip_runs.pop(old_ip, None)
                    self.ip_hits.pop(old_ip, None)
                    self.ip_ports.pop(old_ip, None)
            if len(self.explored_prefixes) > 4096:
                self.explored_prefixes = set(list(self.explored_prefixes)[-2048:])

    def expire_old_anchors(self) -> None:
        cutoff = self.runs - ANCHOR_EXPIRY_RUNS
        stale_keys = [
            k for k, last_run in self.verified_anchors.items()
            if last_run < cutoff or last_run > self.runs
        ]
        for key in stale_keys:
            del self.verified_anchors[key]

    def churn_score(self, ip_text: str) -> float:
        with self.lock:
            runs = self.ip_runs.get(ip_text, 0)
            return (self.ip_hits.get(ip_text, 0) / runs) if runs else 0.0

    def adaptive_timeout(self, ip_text: str, default_timeout: float) -> float:
        prefix = _network_prefix(ip_text)
        with self.lock:
            if prefix and self.prefix_reset_counts.get(prefix, 0) >= 2:
                return min(default_timeout, 1.8)
        return default_timeout

    def anchor_seeds(self) -> list[tuple[str, int, str, int]]:
        with self.lock:
            self.expire_old_anchors()
            anchors = list(self.verified_anchors.keys())
        random.shuffle(anchors)
        return anchors[:6]


SESSION_MEMORY = SessionMeshMemory()


def _quorum_failure_reasons(
    confirmed_live_endpoints: int,
    confirmed_prefixes: int,
    height_spread: int,
    maximum_skew: int,
) -> list[str]:
    reasons: list[str] = []
    if confirmed_live_endpoints < MINIMUM_LIVE_PEERS:
        reasons.append(f"confirmed_live={confirmed_live_endpoints}<{MINIMUM_LIVE_PEERS}")
    if confirmed_prefixes < MINIMUM_UNIQUE_LIVE_PREFIXES:
        reasons.append(f"confirmed_prefixes={confirmed_prefixes}<{MINIMUM_UNIQUE_LIVE_PREFIXES}")
    if height_spread > MAXIMUM_HEIGHT_SPREAD:
        reasons.append(f"height_spread={height_spread}>{MAXIMUM_HEIGHT_SPREAD}")
    if maximum_skew > MAXIMUM_CLOCK_SKEW_SECONDS:
        reasons.append(f"clock_skew={maximum_skew}s>{MAXIMUM_CLOCK_SKEW_SECONDS}s")
    return reasons


def _filter_skew_outliers(skews: list[int]) -> list[int]:
    if len(skews) <= 2:
        return skews
    ordered = sorted(skews)
    median = ordered[len(ordered) // 2]
    sane = [s for s in ordered if abs(s - median) <= 86400]
    return sane or ordered


def _build_discovery_report(
    peer_records: dict[tuple[str, int], dict],
    referral_only: dict[tuple[str, int], dict],
    peer_heights: dict[tuple[str, int], int],
    confirmed_endpoints: set[tuple[str, int]],
    live_prefixes: set[str],
    corroborating_senders: dict[str, set[str]],
    skews: list[int],
    connect_values: list[float],
    handshake_values: list[float],
    jitter_values: list[float],
    maximum_hops: int,
    highest_hop_reached: int,
    stop_reason: str,
    started: float,
    used_fallback: bool,
    retry_used: bool,
    fallback_answered: bool,
    dns_failed_hosts: set[str],
    commit_session_state: bool = True,
) -> dict:
    chain_heights: dict[str, list[int]] = {"BitConnect BCC": [], "BitConnectX BCCX": []}
    for (_ip_text, port), height in peer_heights.items():
        if isinstance(height, int) and height > 0:
            chain_heights.setdefault(_chain_for_port(port), []).append(height)

    bcc_tip, bcc_spread = _consensus_height_info(chain_heights["BitConnect BCC"])
    bccx_tip, bccx_spread = _consensus_height_info(chain_heights["BitConnectX BCCX"])
    consensus_tip, _ = _consensus_height_info(chain_heights["BitConnect BCC"] + chain_heights["BitConnectX BCCX"])
    height_spread = max(bcc_spread, bccx_spread)
    filtered_skews = _filter_skew_outliers(skews)
    maximum_skew = max(filtered_skews) if filtered_skews else 0

    confirmed_prefixes = {
        prefix
        for ip_text, _port in confirmed_endpoints
        for prefix in (_network_prefix(ip_text),)
        if prefix
    }
    failure_reasons = _quorum_failure_reasons(
        len(confirmed_endpoints),
        len(confirmed_prefixes),
        height_spread,
        maximum_skew,
    )
    sufficient_quorum = not failure_reasons

    live_endpoints = {ep for ep, rec in peer_records.items() if rec.get("live")}
    live_ips = {ip for ip, _port in live_endpoints}
    if sufficient_quorum:
        health_state = "Healthy Quorum"
    elif live_endpoints:
        health_state = "Degraded Quorum"
    else:
        health_state = "Isolated"

    ip_ports_seen: dict[str, set[int]] = {}
    for ip_text, port in live_endpoints:
        ip_ports_seen.setdefault(ip_text, set()).add(port)

    def ranking_key(ep: tuple[str, int]) -> tuple:
        ip_text, port = ep
        record = peer_records.get(ep, {})
        confirmed_flag = 1 if (ep in confirmed_endpoints and not record.get("instant_reset")) else 0
        live_flag = 1 if (ep in live_endpoints and not record.get("instant_reset")) else 0
        both_networks = 1 if len(ip_ports_seen.get(ip_text, set())) >= 2 else 0
        corroboration = len(corroborating_senders.get(ip_text, set()))
        churn = SESSION_MEMORY.churn_score(ip_text)
        jitter = record.get("jitter_milliseconds") if isinstance(record.get("jitter_milliseconds"), (int, float)) else 99999.0
        total_latency = (record.get("connect_milliseconds") or 99999.0) + (record.get("handshake_milliseconds") or 0.0)
        return (-confirmed_flag, -both_networks, -live_flag, -corroboration, -churn, jitter, total_latency, ip_text, port)

    ordered_eps = sorted(peer_records.keys(), key=ranking_key)
    best_eps = [ep for ep in ordered_eps if ep in confirmed_endpoints] if sufficient_quorum else []
    best_set = set(best_eps)
    best_ips_by_chain: dict[str, set[str]] = {"BCC": set(), "BCCX": set()}
    for ip_text, port in best_eps:
        best_ips_by_chain[_tag_for_port(port)].add(ip_text)

    fallback_ips = {
        host for host, _port, _magic, _proto in EMERGENCY_FALLBACK_SEEDS
        if host != SEED_HOST
    }

    other_eps: list[tuple[str, int]] = []
    for ep in ordered_eps:
        if ep in best_set:
            continue
        ip_text, port = ep
        tag = _tag_for_port(port)
        if tag == "BCCX" and ip_text in best_ips_by_chain["BCC"] and ep not in confirmed_endpoints:
            continue
        other_eps.append(ep)

    unified_items: list[tuple[str, str, str]] = []
    best_tagged_lines: list[str] = []
    all_raw_lines: list[str] = []
    live_fallback_tagged_lines: list[str] = []

    if best_eps:
        unified_items.append(("# --- Best Combined Peers (BitConnect BCC and BitConnectX BCCX, Verified) ---", "best_header", ""))
        for ip_text, port in best_eps:
            tag = _tag_for_port(port)
            line = format_addnode(ip_text, tag)
            unified_items.append((line, "confirmed_line", format_addnode(ip_text)))
            best_tagged_lines.append(line)
            all_raw_lines.append(format_addnode(ip_text))
    if other_eps:
        unified_items.append(("# --- Other Discovered Peers (BitConnect BCC and BitConnectX BCCX, Unconfirmed) ---", "other_header", ""))
        for ip_text, port in other_eps:
            base_tag = _tag_for_port(port)
            rec = peer_records.get((ip_text, port), {})
            is_conf = (ip_text, port) in confirmed_endpoints
            is_live = bool(rec.get("live"))
            is_fb = ip_text in fallback_ips
            flags: list[str] = []
            if is_conf:
                flags.append("confirmed")
            if is_fb:
                flags.append("seed/fallback")
            if not is_live and not is_conf:
                mode = rec.get("failure_mode")
                if mode and mode != "none":
                    flags.append(mode)
            tag = f"{base_tag} ({', '.join(flags)})" if flags else base_tag
            line = format_addnode(ip_text, tag)
            if is_conf:
                style_tag = "confirmed_line"
            elif is_fb:
                style_tag = "fallback_line"
            elif is_live:
                style_tag = "live_line"
            else:
                style_tag = "dead_line"
            raw_line = format_addnode(ip_text)
            unified_items.append((line, style_tag, raw_line))
            all_raw_lines.append(raw_line)
            if is_conf or is_live:
                live_fallback_tagged_lines.append(line)

    dossiers: dict[str, str] = {}
    per_ip_records: dict[str, list[tuple[int, dict]]] = {}
    combined_records = {**referral_only, **peer_records}
    for (ip_text, port), record in combined_records.items():
        if (ip_text, port) in peer_records:
            per_ip_records.setdefault(ip_text, []).append((port, record))
        ports = sorted(ip_ports_seen.get(ip_text, {port}))
        affinity = "BitConnect BCC and BitConnectX BCCX" if len(ports) >= 2 else _chain_for_port(port)
        config_action = _config_action_for_ports(ports)
        status_label = (
            "confirmed active"
            if (ip_text, port) in confirmed_endpoints
            else ("responding" if record.get("live") else f"not verified ({record.get('failure_mode', 'pending')})")
        )
        h_val = peer_heights.get((ip_text, port))
        height_text = f"{_chain_for_port(port)} height {h_val}" if h_val else "height not reported"
        churn_pct = int(SESSION_MEMORY.churn_score(ip_text) * 100)
        conn_ms = record.get("connect_milliseconds")
        hs_ms = record.get("handshake_milliseconds")
        jit_ms = record.get("jitter_milliseconds")
        dossiers[f"{ip_text}:{port}"] = (
            f"{ip_text}:{port} | Status: {status_label} | Chain: {affinity} | {config_action} | "
            f"{height_text} | Hop: {record.get('hop', 0)} | "
            f"Connect: {conn_ms if conn_ms is not None else 'not measured'} ms | "
            f"Handshake: {hs_ms if hs_ms is not None else 'not measured'} ms | "
            f"Jitter: {jit_ms if jit_ms is not None else 'not measured'} ms | "
            f"Success rate: {churn_pct}%"
        )

    for ip_text, items in per_ip_records.items():
        ports_str = ", ".join(str(p) for p, _ in sorted(items))
        statuses_str = "; ".join(
            f":{p}={'confirmed' if (ip_text, p) in confirmed_endpoints else ('live' if r.get('live') else r.get('failure_mode', 'pending'))}"
            for p, r in sorted(items)
        )
        dossiers[ip_text] = f"{ip_text} | Ports probed: [{ports_str}] | {statuses_str}"

    elapsed_total = round(time.monotonic() - started, 1)
    median_connect = round(_percentile(connect_values, 0.50), 1) if connect_values else 0.0
    median_handshake = round(_percentile(handshake_values, 0.50), 1) if handshake_values else 0.0
    jitter_spread = round(_percentile(jitter_values, 0.95) - _percentile(jitter_values, 0.50), 1) if jitter_values else 0.0

    with SESSION_MEMORY.lock:
        prev_bcc = SESSION_MEMORY.last_chain_tips.get("BitConnect BCC")
        prev_bccx = SESSION_MEMORY.last_chain_tips.get("BitConnectX BCCX")
        prev_snapshot = SESSION_MEMORY.last_snapshot
        run_number = SESSION_MEMORY.runs

    bcc_text = _format_chain_height("BitConnect BCC", bcc_tip, prev_bcc)
    bccx_text = _format_chain_height("BitConnectX BCCX", bccx_tip, prev_bccx)
    curr_snapshot = {"prefixes": set(live_prefixes), "live_ips": set(live_ips), "consensus_tip": consensus_tip}
    run_diff = _compute_run_diff(prev_snapshot, curr_snapshot)

    notes: list[str] = []
    if dns_failed_hosts:
        dns_list = ", ".join(sorted(dns_failed_hosts))
        fallback_state = "fallback IPs responded" if fallback_answered else "fallback IPs also unreachable"
        notes.append(f"DNS lookup failed for {dns_list} ({fallback_state})")
    elif used_fallback:
        notes.append("Used fallback seeds")
    if retry_used:
        notes.append("Retried unconfirmed fallback endpoints")
    notes_suffix = (" | " + " | ".join(notes)) if notes else ""

    if commit_session_state:
        with SESSION_MEMORY.lock:
            SESSION_MEMORY.last_snapshot = curr_snapshot
            if bcc_tip is not None:
                SESSION_MEMORY.last_chain_tips["BitConnect BCC"] = bcc_tip
            if bccx_tip is not None:
                SESSION_MEMORY.last_chain_tips["BitConnectX BCCX"] = bccx_tip
            history_line = (
                f"Run {run_number} | New:{run_diff['new_prefixes']} Drop:{run_diff['dropped_live']} "
                f"dH:{run_diff['height_delta']:+d} | {health_state} | Best:{len(best_eps)} Found:{len(peer_records)} "
                f"Pref:{len(live_prefixes)}(c:{len(confirmed_prefixes)}) | {bcc_text} | {bccx_text} | "
                f"{elapsed_total}s | {stop_reason}{notes_suffix}"
            )
            SESSION_MEMORY.run_history.appendleft(history_line)
            SESSION_MEMORY.health_states.appendleft(health_state)
            history_lines = list(SESSION_MEMORY.run_history)
            health_states = list(SESSION_MEMORY.health_states)
    else:
        with SESSION_MEMORY.lock:
            history_lines = list(SESSION_MEMORY.run_history)
            health_states = list(SESSION_MEMORY.health_states)

    summary_line = (
        f"Run {run_number}: {health_state} | {stop_reason} | "
        f"Best: {len(best_eps)} | Other: {len(other_eps)} | "
        f"Prefixes: {len(live_prefixes)} (conf:{len(confirmed_prefixes)}) | Hops: {highest_hop_reached}/{maximum_hops} | "
        f"{bcc_text} | {bccx_text} | "
        f"Connect: {median_connect}ms | Handshake: {median_handshake}ms | "
        f"Jitter: {jitter_spread}ms{notes_suffix}"
    )

    if failure_reasons:
        dns_note = ""
        if dns_failed_hosts:
            dns_note = (
                f" DNS failed for {', '.join(sorted(dns_failed_hosts))} "
                f"({'fallback responded' if fallback_answered else 'fallback unreachable'})."
            )
        inspector_note = (
            f"Quorum gates not met ({', '.join(failure_reasons)}).{dns_note} "
            "Try increasing Peers/Hops or copy tagged entries from Other Discovered Peers."
        )
    else:
        inspector_note = (
            f"Run {run_number} verified: {len(best_eps)} best peers across "
            f"{len(confirmed_prefixes)} confirmed prefixes. "
            "Click a peer for per-port details, double-click or right-click to copy."
        )

    return {
        "sufficient_quorum": sufficient_quorum,
        "health_state": health_state,
        "best_peers": best_tagged_lines,
        "live_fallback_peers": live_fallback_tagged_lines[:8],
        "other_peers": [format_addnode(ip, _tag_for_port(port)) for ip, port in other_eps],
        "all_raw_peers": all_raw_lines,
        "unified_items": unified_items,
        "unified_lines": [item[0] for item in unified_items],
        "dossiers": dossiers,
        "summary_line": summary_line,
        "inspector_note": inspector_note,
        "history_lines": history_lines,
        "health_states": health_states,
    }


def discover_quorum_peers(
    seed_raw: str,
    maximum_hops: int = 2,
    maximum_peers: int = 32,
    timeout_seconds: float = 3.2,
    workers: int = DEFAULT_WORKERS,
    stop_event: threading.Event | None = None,
    on_progress=None,
) -> dict:
    with SESSION_MEMORY.lock:
        SESSION_MEMORY.runs += 1
    vantage = _check_local_vantage()
    seeds = _parse_seeds(seed_raw) or _parse_seeds(DEFAULT_SEEDS)
    hop_buckets: dict[int, deque[tuple[str, int, int, str, int, str]]] = {h: deque() for h in range(maximum_hops + 1)}
    visited: set[tuple[str, int]] = set()
    prefix_queued: dict[str, int] = {}
    cluster_queued: dict[str, int] = {}
    provenance_hops: dict[tuple[str, int], int] = {}
    corroborating_senders: dict[str, set[str]] = {}
    dns_failed_hosts: set[str] = set()

    def enqueue_hop(
        ip_text: str,
        port: int,
        hop: int,
        magic: str,
        protocol_version: int,
        source: str,
        allow_overflow: bool = False,
    ) -> bool:
        if hop < 0 or hop > maximum_hops or (ip_text, port) in visited:
            return False
        prefix = _network_prefix(ip_text)
        cluster = _cluster_key(ip_text)
        if not prefix:
            return False
        prefix_cap = MAXIMUM_PER_PREFIX_QUEUE + (2 if allow_overflow else 0)
        cluster_cap = MAXIMUM_PER_CLUSTER_QUEUE + (2 if allow_overflow else 0)
        if prefix_queued.get(prefix, 0) >= prefix_cap or cluster_queued.get(cluster, 0) >= cluster_cap:
            return False
        if len(visited) >= maximum_peers * 16:
            return False
        visited.add((ip_text, port))
        prefix_queued[prefix] = prefix_queued.get(prefix, 0) + 1
        cluster_queued[cluster] = cluster_queued.get(cluster, 0) + 1
        provenance_hops[(ip_text, port)] = hop
        entry = (ip_text, port, hop, magic, protocol_version, source)
        if hop >= 2 and prefix not in SESSION_MEMORY.explored_prefixes:
            hop_buckets[hop].appendleft(entry)
        else:
            hop_buckets[hop].append(entry)
        return True

    for anchor_ip, anchor_port, anchor_magic, anchor_protocol in SESSION_MEMORY.anchor_seeds():
        enqueue_hop(anchor_ip, anchor_port, 0, anchor_magic, anchor_protocol, "session anchor", allow_overflow=True)

    for host, explicit_port in seeds:
        ports_to_try = [explicit_port] if explicit_port else [t["port"] for t in TARGETS]
        for port in ports_to_try:
            target = next((t for t in TARGETS if t["port"] == port), TARGETS[0])
            for ip_text in _resolve_dual_stack(host, port, vantage=vantage, failed_hosts=dns_failed_hosts):
                enqueue_hop(ip_text, port, 0, target["magic"], target["protocol_version"], "seed lookup", allow_overflow=True)

    used_fallback = False
    if not any(hop_buckets.values()):
        used_fallback = True
        for host, port, magic, protocol_version in EMERGENCY_FALLBACK_SEEDS:
            for ip_text in _resolve_dual_stack(host, port, vantage=vantage, failed_hosts=dns_failed_hosts):
                enqueue_hop(ip_text, port, 0, magic, protocol_version, "fallback seed", allow_overflow=True)

    peer_records: dict[tuple[str, int], dict] = {}
    referral_only: dict[tuple[str, int], dict] = {}
    confirmed_endpoints: set[tuple[str, int]] = set()
    live_prefixes: set[str] = set()
    peer_heights: dict[tuple[str, int], int] = {}
    skews: list[int] = []
    jitter_values: list[float] = []
    connect_values: list[float] = []
    handshake_values: list[float] = []
    probed = 0
    completed_hops: set[int] = set()
    started = time.monotonic()
    pool_workers = max(1, min(workers, MAXIMUM_WORKERS))
    triage_targets: list[tuple[str, int, int, str, int]] = []
    fallback_answered = False
    stopped_phase: str | None = None

    def ingest_record(record: dict, ip_text: str, port: int, hop: int, magic: str, proto: int, is_fallback: bool = False) -> None:
        nonlocal fallback_answered
        ep = (ip_text, port)
        completed_hops.add(hop)
        SESSION_MEMORY.record_probe(record, magic, proto)
        record["hop"] = hop
        referral_only.pop(ep, None)
        existing = peer_records.get(ep)
        if existing is None or record.get("live") or not existing.get("live"):
            peer_records[ep] = record
        if record.get("live"):
            if is_fallback:
                fallback_answered = True
            prefix = _network_prefix(ip_text)
            if prefix:
                live_prefixes.add(prefix)
            if isinstance(record.get("height"), int) and record["height"] > 0:
                peer_heights[ep] = record["height"]
            if isinstance(record.get("clock_skew_seconds"), int):
                skews.append(abs(record["clock_skew_seconds"]))
            if isinstance(record.get("connect_milliseconds"), (int, float)):
                connect_values.append(float(record["connect_milliseconds"]))
            if isinstance(record.get("handshake_milliseconds"), (int, float)):
                handshake_values.append(float(record["handshake_milliseconds"]))
        if record.get("confirmed_live") and not record.get("instant_reset"):
            confirmed_endpoints.add(ep)
        if isinstance(record.get("jitter_milliseconds"), (int, float)):
            jitter_values.append(float(record["jitter_milliseconds"]))

    pool = ThreadPoolExecutor(max_workers=pool_workers)
    try:
        while probed < maximum_peers and any(hop_buckets.values()):
            if stop_event and stop_event.is_set():
                stopped_phase = "crawl"
                break
            batch: list[tuple[str, int, int, str, int, str]] = []
            for hop_level in range(maximum_hops + 1):
                while hop_buckets[hop_level] and (probed + len(batch)) < maximum_peers and len(batch) < pool_workers:
                    batch.append(hop_buckets[hop_level].popleft())
                if (probed + len(batch)) >= maximum_peers or len(batch) >= pool_workers:
                    break
            if not batch:
                break

            active_hop = max(item[2] for item in batch)
            if on_progress:
                live_ep_count = sum(1 for r in peer_records.values() if r.get("live"))
                on_progress(
                    f"Checking peers | Hop {active_hop}/{maximum_hops} | "
                    f"Checked {probed + len(batch)}/{maximum_peers} | "
                    f"Live: {live_ep_count} | Prefixes: {len(live_prefixes)}"
                )

            future_map = {
                pool.submit(
                    _probe_peer_samples,
                    ip_text,
                    port,
                    magic,
                    protocol_version,
                    SESSION_MEMORY.adaptive_timeout(ip_text, timeout_seconds),
                    1,
                    stop_event,
                ): (ip_text, port, hop, magic, protocol_version, source_label)
                for ip_text, port, hop, magic, protocol_version, source_label in batch
            }
            for future in as_completed(future_map):
                ip_text, port, hop, magic, protocol_version, source_label = future_map[future]
                probed += 1
                try:
                    record = future.result()
                except Exception:
                    record = {"ip": ip_text, "port": port, "live": False, "confirmed_live": False, "instant_reset": False, "discovered_peers": []}
                ingest_record(record, ip_text, port, hop, magic, protocol_version, is_fallback=(source_label == "fallback seed"))
                if record.get("live") and not record.get("instant_reset"):
                    triage_targets.append((ip_text, port, hop, magic, protocol_version))

                for discovered_ip, discovered_port, _ts in record.get("discovered_peers", []):
                    corroborating_senders.setdefault(discovered_ip, set()).add(ip_text)
                    discovered_prefix = _network_prefix(discovered_ip)
                    if not discovered_prefix:
                        continue
                    dep = (discovered_ip, discovered_port)
                    if dep not in peer_records and dep not in referral_only:
                        referral_only[dep] = {
                            "ip": discovered_ip,
                            "port": discovered_port,
                            "live": False,
                            "confirmed_live": False,
                            "instant_reset": False,
                            "jitter_milliseconds": None,
                            "hop": hop + 1,
                        }
                    if hop + 1 <= maximum_hops:
                        enqueue_hop(
                            discovered_ip,
                            discovered_port,
                            hop + 1,
                            magic,
                            protocol_version,
                            f"shared by {ip_text}",
                            allow_overflow=(hop + 1 >= 2 and discovered_prefix not in live_prefixes),
                        )

        confirm_cap = min(32, max(12, maximum_peers // 4))
        confirm_pool: list[tuple[str, int, int, str, int]] = []
        seen_confirm_prefixes: set[str] = set()
        for item in triage_targets:
            prefix = _network_prefix(item[0]) or item[0]
            if prefix not in seen_confirm_prefixes:
                seen_confirm_prefixes.add(prefix)
                confirm_pool.append(item)
                if len(confirm_pool) >= confirm_cap:
                    break
        if len(confirm_pool) < confirm_cap:
            for item in reversed(triage_targets):
                if item not in confirm_pool:
                    confirm_pool.append(item)
                    if len(confirm_pool) >= confirm_cap:
                        break

        if confirm_pool and not (stop_event and stop_event.is_set()):
            confirm_futures = {
                pool.submit(
                    _probe_peer_samples,
                    ip_text,
                    port,
                    magic,
                    protocol_version,
                    SESSION_MEMORY.adaptive_timeout(ip_text, timeout_seconds),
                    JITTER_SAMPLES,
                    stop_event,
                ): (ip_text, port, hop, magic, protocol_version)
                for ip_text, port, hop, magic, protocol_version in confirm_pool
            }
            for future in as_completed(confirm_futures):
                ip_text, port, hop, magic, protocol_version = confirm_futures[future]
                try:
                    confirmed_record = future.result()
                except Exception:
                    continue
                ingest_record(confirmed_record, ip_text, port, provenance_hops.get((ip_text, port), hop), magic, protocol_version)
        elif stop_event and stop_event.is_set() and confirm_pool and stopped_phase is None:
            stopped_phase = "confirmation"

        if not (stop_event and stop_event.is_set()):
            dual_checks: list[tuple[str, int, str, int]] = []
            seen_dual_ips: set[str] = set()
            for (ip_text, port), record in peer_records.items():
                if ip_text in seen_dual_ips or not record.get("live"):
                    continue
                seen_dual_ips.add(ip_text)
                other_port = 33089 if port == 9239 else 9239
                other_target = next((t for t in TARGETS if t["port"] == other_port), None)
                if other_target and (ip_text, other_port) not in peer_records:
                    dual_checks.append((ip_text, other_port, other_target["magic"], other_target["protocol_version"]))
                if len(dual_checks) >= 16:
                    break
            if dual_checks:
                alt_futures = {
                    pool.submit(
                        _probe_peer_samples,
                        ip_text,
                        other_port,
                        o_magic,
                        o_proto,
                        min(timeout_seconds, 1.8),
                        1,
                        stop_event,
                    ): (ip_text, other_port, o_magic, o_proto)
                    for ip_text, other_port, o_magic, o_proto in dual_checks
                }
                for future in as_completed(alt_futures):
                    ip_text, other_port, o_magic, o_proto = alt_futures[future]
                    try:
                        alt = future.result()
                    except Exception:
                        continue
                    ingest_record(alt, ip_text, other_port, 0, o_magic, o_proto)
        elif stop_event and stop_event.is_set() and stopped_phase is None:
            stopped_phase = "dual-chain check"

        highest_hop_reached = max(completed_hops) if completed_hops else 0
        if stop_event and stop_event.is_set():
            stop_reason = f"Stopped by user ({stopped_phase or 'crawl'})"
        elif probed >= maximum_peers:
            stop_reason = "Peer limit reached"
        else:
            stop_reason = f"No more referrals at hop {highest_hop_reached}"
    finally:
        try:
            pool.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            pool.shutdown(wait=False)

    report = _build_discovery_report(
        peer_records,
        referral_only,
        peer_heights,
        confirmed_endpoints,
        live_prefixes,
        corroborating_senders,
        skews,
        connect_values,
        handshake_values,
        jitter_values,
        maximum_hops,
        highest_hop_reached,
        stop_reason,
        started,
        used_fallback,
        retry_used=False,
        fallback_answered=fallback_answered,
        dns_failed_hosts=dns_failed_hosts,
        commit_session_state=False,
    )

    retry_used = False
    if not report["best_peers"] and not (stop_event and stop_event.is_set()):
        pending_retry = []
        for host, port, magic, proto in EMERGENCY_FALLBACK_SEEDS:
            if host == SEED_HOST:
                continue
            resolved = _resolve_dual_stack(host, port, vantage=vantage, failed_hosts=dns_failed_hosts) if ("." in host or ":" in host) else [host]
            for ip_text in resolved:
                if (ip_text, port) not in confirmed_endpoints and (ip_text, port, magic, proto) not in pending_retry:
                    pending_retry.append((ip_text, port, magic, proto))
        if pending_retry:
            retry_used = True
            if on_progress:
                on_progress("Quorum incomplete; retrying remaining fallback endpoints...")
            retry_futures = {
                pool.submit(
                    _probe_peer_samples,
                    ip_text,
                    port,
                    magic,
                    proto,
                    timeout_seconds,
                    JITTER_SAMPLES,
                    stop_event,
                ): (ip_text, port, magic, proto)
                for ip_text, port, magic, proto in pending_retry[:12]
            }
            for future in as_completed(retry_futures):
                ip_text, port, magic, proto = retry_futures[future]
                try:
                    rec = future.result()
                except Exception:
                    continue
                ingest_record(rec, ip_text, port, 0, magic, proto, is_fallback=True)
    elif stop_event and stop_event.is_set() and not report["best_peers"]:
        stop_reason = "Stopped by user (before retry)"

    return _build_discovery_report(
        peer_records,
        referral_only,
        peer_heights,
        confirmed_endpoints,
        live_prefixes,
        corroborating_senders,
        skews,
        connect_values,
        handshake_values,
        jitter_values,
        maximum_hops,
        highest_hop_reached,
        stop_reason,
        started,
        used_fallback,
        retry_used=retry_used,
        fallback_answered=fallback_answered,
        dns_failed_hosts=dns_failed_hosts,
        commit_session_state=True,
    )


def main() -> int:
    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry(f"{WINDOW_W}x{WINDOW_H}")
    root.minsize(WINDOW_W, WINDOW_H)
    root.resizable(True, True)
    _apply_window_icon(root)
    _apply_theme(root)

    stop_event = threading.Event()
    latest: dict[str, object] = {
        "best_peers": [],
        "live_fallback_peers": [],
        "other_peers": [],
        "all_raw_peers": [],
        "unified_items": [],
        "unified_lines": [],
        "dossiers": {},
        "health_states": [],
    }

    status_variable = tk.StringVar(
        value="Ready  |  BitConnect BCC and BitConnectX BCCX combined peer check  |  Click Find Peers to start"
    )
    _, png_present = _resource_path(ICON_PNG_NAME)
    initial_inspector = (
        IDLE_INSPECTOR_TEXT
        if png_present
        else f"{IDLE_INSPECTOR_TEXT}  |  Note: {ICON_PNG_NAME} not found next to app (fallback icon active)."
    )
    inspector_variable = tk.StringVar(value=initial_inspector)
    hover_variable = tk.StringVar(value=IDLE_HOVER_TEXT)

    brand_bar = ttk.Frame(root, style="BrandHeader.TFrame", padding=(8, 6, 8, 2))
    brand_bar.pack(fill="x", side="top")

    brand_link = ttk.Frame(brand_bar, style="BrandHeader.TFrame", cursor="hand2")
    brand_link.pack(side="left")

    brand_icon_label = ttk.Label(brand_link, background=PALETTE["bg"], cursor="hand2")
    brand_icon_label.pack(side="left", padx=(0, 8))
    emblem = _load_brand_emblem(target_size=44)
    if emblem is not None:
        brand_icon_label.configure(image=emblem)
        brand_icon_label._thumb_image = emblem  # type: ignore[attr-defined]

    brand_title_label = ttk.Label(
        brand_link,
        text="chainConnect.network - bitconnectGateway Peer-To-Peer Verifier",
        style="BrandTitle.TLabel",
        cursor="hand2",
    )
    brand_title_label.pack(side="left")

    def open_project_repository(_event=None) -> None:
        webbrowser.open_new(REPO_URL)
        inspector_variable.set(
            "Opened the project repository in your web browser. Nothing on your computer was modified."
        )

    for brand_widget in (brand_link, brand_icon_label, brand_title_label):
        brand_widget.bind("<Button-1>", open_project_repository)

    def bind_hover(widget, message: str) -> None:
        widget.bind("<Enter>", lambda _e, m=message: hover_variable.set(m), add="+")
        widget.bind("<Leave>", lambda _e: hover_variable.set(IDLE_HOVER_TEXT), add="+")

    brand_hover_msg = (
        "Read-only, watch-only peer checker for BitConnect BCC and BitConnectX BCCX. "
        "Click to open the project repository on GitHub."
    )
    for brand_widget in (brand_link, brand_icon_label, brand_title_label):
        bind_hover(brand_widget, brand_hover_msg)

    top_bar = ttk.Frame(root, style="App.TFrame", padding=(8, 4, 8, 3))
    top_bar.pack(fill="x", side="top")
    top_bar.columnconfigure(1, weight=1)

    seed_variable = tk.StringVar(value=DEFAULT_SEEDS)
    hops_variable = tk.StringVar(value="2")
    peers_variable = tk.StringVar(value="32")
    workers_variable = tk.StringVar(value=str(DEFAULT_WORKERS))

    ttk.Label(top_bar, text="Seed Address:", style="App.TLabel").grid(row=0, column=0, sticky="w")
    seed_entry = ttk.Entry(top_bar, textvariable=seed_variable, style="App.TEntry")
    seed_entry.grid(row=0, column=1, columnspan=5, padx=(6, 0), sticky="ew")
    bind_hover(
        seed_entry,
        "Comma- or newline-separated hosts/IPs to check without fixed ports so both chains are tested. "
        "Unconfirmed fallback endpoints are retried only if quorum is incomplete.",
    )

    params_row = ttk.Frame(top_bar, style="App.TFrame")
    params_row.grid(row=1, column=0, columnspan=6, sticky="w", pady=(4, 0))

    ttk.Label(params_row, text="Hops (of 6):", style="App.TLabel").pack(side="left")
    hops_entry = ttk.Entry(params_row, textvariable=hops_variable, style="App.TEntry", width=4)
    hops_entry.pack(side="left", padx=(4, 12))
    bind_hover(hops_entry, "Referral steps to walk from 0 to 6 (default 2).")

    ttk.Label(params_row, text="Peers (of 256):", style="App.TLabel").pack(side="left")
    peers_entry = ttk.Entry(params_row, textvariable=peers_variable, style="App.TEntry", width=5)
    peers_entry.pack(side="left", padx=(4, 12))
    bind_hover(peers_entry, "Total peer checks per run from 1 to 256 (default 32).")

    ttk.Label(params_row, text="Workers (of 16):", style="App.TLabel").pack(side="left")
    workers_entry = ttk.Entry(params_row, textvariable=workers_variable, style="App.TEntry", width=4)
    workers_entry.pack(side="left", padx=(4, 0))
    bind_hover(workers_entry, "Simultaneous peer checks from 1 to 16 (default 6).")

    status_label = ttk.Label(root, textvariable=status_variable, style="Status.TLabel", anchor="w")
    status_label.pack(fill="x", padx=8, pady=(0, 2))
    bind_hover(status_label, "Shows live progress, quorum health, stop reason, chain heights, and timing.")

    inspector_label = ttk.Label(root, textvariable=inspector_variable, style="Inspector.TLabel", anchor="w")
    inspector_label.pack(fill="x", padx=8, pady=(0, 2))
    bind_hover(inspector_label, "Shows details for the clicked peer, quorum gates, or which .conf file to update.")

    health_canvas = tk.Canvas(
        root,
        height=8,
        bg=PALETTE["surface"],
        highlightthickness=1,
        highlightbackground=PALETTE["border"],
    )
    health_canvas.pack(fill="x", padx=8, pady=(0, 3))
    health_canvas.bind(
        "<Button-1>",
        lambda _e: inspector_variable.set(
            "Health strip (last 5 runs): green = Healthy Quorum, orange = Degraded Quorum, red = Isolated."
        ),
    )
    bind_hover(health_canvas, "Five-run health strip. Click for guidance.")

    def render_health_bar(states: list[str]) -> None:
        health_canvas.delete("all")
        width = max(1, health_canvas.winfo_width() or (WINDOW_W - 16))
        slot_w = width / MAX_HISTORY_RUNS
        for idx in range(MAX_HISTORY_RUNS):
            if idx < len(states):
                state = states[idx]
                color = (
                    PALETTE["good_bar"]
                    if state == "Healthy Quorum"
                    else (PALETTE["warn_bar"] if state == "Degraded Quorum" else PALETTE["bad_bar"])
                )
                outline_c = PALETTE["border_soft"]
            else:
                color = PALETTE["surface_alt"]
                outline_c = PALETTE["border"]
            health_canvas.create_rectangle(idx * slot_w + 1, 1, (idx + 1) * slot_w - 1, 7, fill=color, outline=outline_c)

    button_bar = ttk.Frame(root, style="App.TFrame", padding=(8, 4, 8, 8))
    button_bar.pack(fill="x", side="bottom")
    for column_index in range(4):
        button_bar.columnconfigure(column_index, weight=1, uniform="buttons")

    def copy_lines(lines: list[str], label: str) -> None:
        payload = "\n".join(lines)
        try:
            root.clipboard_clear()
            if payload:
                root.clipboard_append(payload)
            inspector_variable.set(
                f"{label} copied to clipboard. Check # BCC / # BCCX tags before pasting into .conf files."
                if payload else f"No {label.lower()} available to copy."
            )
        except Exception:
            inspector_variable.set("Clipboard unavailable on this session.")

    def request_stop() -> None:
        stop_event.set()
        inspector_variable.set("Stopping after in-flight socket checks finish...")

    find_button = ttk.Button(button_bar, text="Find Peers", style="Primary.TButton")
    stop_button = ttk.Button(
        button_bar,
        text="Stop Search",
        style="Stop.TButton",
        state="disabled",
        command=request_stop,
    )
    copy_best_button = ttk.Button(
        button_bar,
        text="Copy Best Peers",
        style="Secondary.TButton",
        command=lambda: copy_lines(
            list(latest["best_peers"] or latest["live_fallback_peers"]),
            "Best / live peer lines" if latest["best_peers"] else "Live fallback peer lines",
        ),
    )
    copy_all_button = ttk.Button(
        button_bar,
        text="Copy All Peers",
        style="Secondary.TButton",
        command=lambda: copy_lines(
            list(latest["all_raw_peers"]),
            "All discovered peer lines",
        ),
    )
    find_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))
    stop_button.grid(row=0, column=1, sticky="ew", padx=4)
    copy_best_button.grid(row=0, column=2, sticky="ew", padx=4)
    copy_all_button.grid(row=0, column=3, sticky="ew", padx=(4, 0))

    bind_hover(find_button, "Starts a read-only P2P handshake check. Never touches wallets, keys, or RPC.")
    bind_hover(stop_button, "Stops the active search after in-flight socket checks finish.")
    bind_hover(copy_best_button, "Copies verified peer lines (or live responders if quorum is degraded).")
    bind_hover(copy_all_button, "Copies all discovered addnode= lines to your clipboard.")

    history_frame = ttk.Frame(root, style="Card.TFrame", padding=3)
    history_frame.pack(fill="x", side="bottom", padx=8, pady=(2, 2))
    history_frame.columnconfigure(0, weight=1)
    ttk.Label(history_frame, text="Recent Search Runs (Last Five Runs)", style="HistoryHeader.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="ew", pady=(0, 2)
    )
    history_text = tk.Text(
        history_frame,
        font=root._history_font,
        bg=PALETTE["surface"],
        fg=PALETTE["text"],
        wrap="none",
        height=4,
        relief="flat",
        highlightthickness=1,
        highlightbackground=PALETTE["border"],
        padx=6,
        pady=3,
        undo=False,
    )
    history_h_scroll = ttk.Scrollbar(
        history_frame, orient="horizontal", style="Dark.Horizontal.TScrollbar", command=history_text.xview
    )
    history_text.configure(xscrollcommand=history_h_scroll.set)
    history_text.grid(row=1, column=0, sticky="ew")
    history_h_scroll.grid(row=2, column=0, sticky="ew")
    history_text.bind("<Key>", lambda event: None if ((event.state & 0x4) and event.keysym.lower() in ("c", "a")) else "break")
    bind_hover(history_text, "In-memory history of up to five recent runs with deltas first.")

    hover_label = ttk.Label(root, textvariable=hover_variable, style="HoverReadout.TLabel", anchor="w")
    hover_label.pack(fill="x", padx=8, pady=(2, 2))
    bind_hover(hover_label, IDLE_HOVER_TEXT)

    unified_frame = ttk.Frame(root, style="Card.TFrame", padding=3)
    unified_frame.pack(fill="both", expand=True, padx=8, pady=(0, 2))
    unified_frame.columnconfigure(0, weight=1)
    unified_frame.rowconfigure(1, weight=1)

    ttk.Label(
        unified_frame,
        text="Unified Peer List (BitConnect BCC and BitConnectX BCCX — Best Confirmed First, Then Other Discovered)",
        style="UnifiedHeader.TLabel",
    ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 3))

    unified_text = tk.Text(
        unified_frame,
        font=root._mono_font,
        bg=PALETTE["surface"],
        fg=PALETTE["text"],
        selectbackground=PALETTE["select_bg"],
        selectforeground=PALETTE["text"],
        wrap="none",
        relief="flat",
        highlightthickness=1,
        highlightbackground=PALETTE["border_soft"],
        highlightcolor=PALETTE["orange"],
        padx=6,
        pady=4,
        height=10,
        undo=False,
    )
    unified_v_scroll = ttk.Scrollbar(
        unified_frame, orient="vertical", style="Dark.Vertical.TScrollbar", command=unified_text.yview
    )
    unified_h_scroll = ttk.Scrollbar(
        unified_frame, orient="horizontal", style="Dark.Horizontal.TScrollbar", command=unified_text.xview
    )
    unified_text.configure(yscrollcommand=unified_v_scroll.set, xscrollcommand=unified_h_scroll.set)
    unified_text.grid(row=1, column=0, sticky="nsew")
    unified_v_scroll.grid(row=1, column=1, sticky="ns")
    unified_h_scroll.grid(row=2, column=0, sticky="ew")

    unified_text.tag_configure("best_header", foreground=PALETTE["mint"])
    unified_text.tag_configure("other_header", foreground=PALETTE["orange"])
    unified_text.tag_configure("confirmed_line", foreground=PALETTE["mint"])
    unified_text.tag_configure("fallback_line", foreground=PALETTE["fallback_tag"])
    unified_text.tag_configure("live_line", foreground=PALETTE["text"])
    unified_text.tag_configure("dead_line", foreground=PALETTE["dead_tag"])

    def on_unified_key(event) -> str | None:
        if (event.state & 0x4) and event.keysym.lower() in ("c", "a"):
            return None
        if event.keysym in ("Left", "Right", "Up", "Down", "Home", "End", "Prior", "Next"):
            return None
        return "break"

    def _extract_addnode_value(line: str) -> str:
        raw = line.removeprefix("addnode=").strip()
        if "#" in raw:
            raw = raw.split("#", 1)[0].strip()
        return raw

    def _port_hint_from_line(line: str) -> int | None:
        if "# BCCX" in line:
            return 33089
        if "# BCC" in line:
            return 9239
        return None

    def _current_peer_line() -> str:
        line = unified_text.get("insert linestart", "insert lineend").strip()
        return line if line.startswith("addnode=") else ""

    def on_unified_click(_event=None) -> None:
        line = _current_peer_line()
        if not line:
            return
        raw_addr = _extract_addnode_value(line)
        lookup_key = raw_addr[1:-1] if (raw_addr.startswith("[") and raw_addr.endswith("]")) else raw_addr
        port_hint = _port_hint_from_line(line)
        dossiers = latest["dossiers"]  # type: ignore[assignment]
        detail = (
            dossiers.get(f"{lookup_key}:{port_hint}") if port_hint else None
        ) or dossiers.get(
            lookup_key,
            f"{lookup_key} | Verify chain port before adding to bitconnect.conf or bitconnectx.conf.",
        )
        inspector_variable.set(detail)

    def on_unified_double_click(_event=None) -> None:
        line = _current_peer_line()
        if not line:
            return
        raw_line = _extract_addnode_value(line)
        copy_str = f"addnode={raw_line}"
        root.clipboard_clear()
        root.clipboard_append(copy_str)
        inspector_variable.set(f"Copied {copy_str} to clipboard. Paste into bitconnect.conf or bitconnectx.conf to match.")

    context_menu = tk.Menu(root, tearoff=0, bg=PALETTE["surface_alt"], fg=PALETTE["text"])

    def copy_context_raw() -> None:
        on_unified_double_click()

    def copy_context_tagged() -> None:
        line = _current_peer_line()
        if not line:
            return
        root.clipboard_clear()
        root.clipboard_append(line)
        inspector_variable.set(f"Copied tagged line: {line}")

    context_menu.add_command(label="Copy raw addnode= line", command=copy_context_raw)
    context_menu.add_command(label="Copy tagged addnode= line", command=copy_context_tagged)

    def on_unified_context_menu(event) -> str:
        line = _current_peer_line()
        if line:
            context_menu.tk_popup(event.x_root, event.y_root)
        return "break"

    unified_text.bind("<Key>", on_unified_key)
    unified_text.bind("<ButtonRelease-1>", on_unified_click)
    unified_text.bind("<Double-Button-1>", on_unified_double_click)
    unified_text.bind("<Button-3>", on_unified_context_menu)
    bind_hover(unified_text, "Click for per-port details, double-click for raw copy, right-click for raw/tagged copy.")

    def on_resize(_event=None) -> None:
        states = list(latest["health_states"]) if latest["health_states"] else list(SESSION_MEMORY.health_states)  # type: ignore[arg-type]
        render_health_bar(states)
        usable = max(360, (root.winfo_width() or WINDOW_W) - 28)
        status_label.configure(wraplength=usable)
        inspector_label.configure(wraplength=usable)
        hover_label.configure(wraplength=usable)

    root.bind("<Configure>", on_resize)

    def on_close() -> None:
        stop_event.set()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)

    running_flag = {"active": False}

    def run_search(_event=None) -> None:
        if running_flag["active"]:
            return
        running_flag["active"] = True
        stop_event.clear()
        find_button.configure(state="disabled")
        stop_button.configure(state="normal")
        invalid_fields: list[str] = []
        try:
            hops = max(0, min(MAXIMUM_HOPS, int(hops_variable.get())))
        except ValueError:
            hops = 2
            invalid_fields.append("Hops")
        try:
            peers = max(1, min(MAXIMUM_PEERS, int(peers_variable.get())))
        except ValueError:
            peers = 32
            invalid_fields.append("Peers")
        try:
            workers = max(1, min(MAXIMUM_WORKERS, int(workers_variable.get())))
        except ValueError:
            workers = DEFAULT_WORKERS
            invalid_fields.append("Workers")
        if invalid_fields:
            inspector_variable.set(f"Using defaults for: {', '.join(invalid_fields)}.")
        estimated = estimate_search_seconds(hops, peers, workers=workers)
        status_variable.set(f"Starting search... estimated time: {estimated:.0f}s")

        def progress(message: str) -> None:
            root.after(0, lambda m=message: status_variable.set(m))

        def work() -> None:
            result = discover_quorum_peers(
                seed_variable.get(),
                hops,
                peers,
                workers=workers,
                stop_event=stop_event,
                on_progress=progress,
            )

            def done() -> None:
                latest["best_peers"] = list(result["best_peers"])
                latest["live_fallback_peers"] = list(result["live_fallback_peers"])
                latest["other_peers"] = list(result["other_peers"])
                latest["all_raw_peers"] = list(result["all_raw_peers"])
                latest["unified_items"] = list(result["unified_items"])
                latest["unified_lines"] = list(result["unified_lines"])
                latest["dossiers"] = dict(result["dossiers"])
                latest["health_states"] = list(result["health_states"])
                unified_text.delete("1.0", "end")
                for line, style_tag, _raw in latest["unified_items"]:  # type: ignore[attr-defined]
                    if style_tag:
                        unified_text.insert("end", line + "\n", style_tag)
                    else:
                        unified_text.insert("end", line + "\n")
                status_variable.set(result["summary_line"])
                inspector_variable.set(result["inspector_note"])
                history_text.delete("1.0", "end")
                history_text.insert("1.0", "\n".join(result["history_lines"]))
                render_health_bar(result["health_states"])
                find_button.configure(state="normal")
                stop_button.configure(state="disabled")
                running_flag["active"] = False

            root.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    for entry_widget in (seed_entry, hops_entry, peers_entry, workers_entry):
        entry_widget.bind("<Return>", run_search)
    root.bind("<Escape>", lambda _e: request_stop() if running_flag["active"] else None)

    find_button.configure(command=run_search)
    render_health_bar([])
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
