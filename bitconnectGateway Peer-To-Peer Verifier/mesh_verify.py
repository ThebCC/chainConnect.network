#!/usr/bin/env python3
"""
chainConnect.network - bitconnectGateway Peer-To-Peer Verifier (v2 Overhaul)
Watch-only desktop peer checker for BitConnect BCC and BitConnectX BCCX.
Explicit user-triggered outbound TCP handshakes (version/verack/getaddr) only:
zero RPC, zero wallet/config file touch, zero disk persistence, zero listeners.
"""

from __future__ import annotations

import hashlib
import ipaddress
import platform
import socket
import struct
import sys
import threading
import time
import tkinter as tk
import webbrowser
from collections import deque
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from tkinter import ttk

APP_TITLE = "chainConnect.network - bitconnectGateway Peer-To-Peer Verifier"
REPO_URL = "https://github.com/ThebCC/chainConnect.network"
DEFAULT_SEEDS = "chainconnect.network, 144.202.27.52"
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

FALLBACK_SEEDS = [
    ("chainconnect.network", 9239, "325e6f86", 60013),
    ("chainconnect.network", 33089, "b8087209", 60013),
    ("144.202.27.52", 9239, "325e6f86", 60013),
    ("144.202.27.52", 33089, "b8087209", 60013),
]

DEFAULT_WORKERS = 6
MAXIMUM_WORKERS = 16
MAXIMUM_HOPS = 4
MAXIMUM_PEERS = 256
MAXIMUM_ADDR_PER_PEER = 64
MAX_HISTORY_RUNS = 5
ANCHOR_EXPIRY_RUNS = 5


def _resource_path(filename: str) -> tuple[Path, bool]:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    for candidate in (base / filename, Path.cwd() / filename):
        if candidate.exists():
            return candidate, True
    return base / filename, False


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
            img = tk.PhotoImage(file=str(png_path))
            root.iconphoto(True, img)
            root._icon_image = img  # type: ignore[attr-defined]
    except Exception:
        pass


def _load_brand_emblem(target_size: int = 44) -> tk.PhotoImage | None:
    png_path, png_ok = _resource_path(ICON_PNG_NAME)
    if not png_ok:
        return None
    try:
        raw = tk.PhotoImage(file=str(png_path))
        largest = max(1, raw.width(), raw.height())
        if largest > target_size:
            scale = max(1, round(largest / target_size))
            return raw.subsample(scale, scale)
        return raw
    except Exception:
        return None


def _double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def _encode_var_str(text: str) -> bytes:
    raw = text.encode("utf-8")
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


def _build_p2p_msg(magic_hex: str, command: str, payload: bytes) -> bytes:
    magic = bytes.fromhex(magic_hex)
    checksum = _double_sha256(payload)[:4]
    return magic + command.encode("ascii").ljust(12, b"\x00") + struct.pack("<I", len(payload)) + checksum + payload


def _recv_exact(sock: socket.socket, length: int) -> tuple[bytes, bool]:
    buf = bytearray()
    closed = False
    while len(buf) < length:
        chunk = sock.recv(length - len(buf))
        if not chunk:
            closed = True
            break
        buf.extend(chunk)
    return bytes(buf), closed


def _network_prefix(ip_text: str) -> str | None:
    try:
        addr = ipaddress.ip_address(ip_text)
    except ValueError:
        return None
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if (
        addr.is_loopback
        or addr.is_private
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_unspecified
        or addr.is_reserved
    ):
        return None
    if isinstance(addr, ipaddress.IPv4Address):
        return str(ipaddress.ip_network(f"{addr}/24", strict=False))
    return str(ipaddress.ip_network(f"{addr}/48", strict=False))


def _tag_for_port(port: int) -> str:
    return "BCCX" if port == 33089 else "BCC"


def _chain_for_port(port: int) -> str:
    return "BitConnectX BCCX" if port == 33089 else "BitConnect BCC"


def format_addnode(ip_text: str, tag: str | None = None) -> str:
    cleaned = ip_text.strip()
    base = f"addnode=[{cleaned}]" if (":" in cleaned and not cleaned.startswith("[")) else f"addnode={cleaned}"
    return f"{base}  # {tag}" if tag else base


def _parse_seeds(raw_text: str) -> list[tuple[str, int | None]]:
    out: list[tuple[str, int | None]] = []
    for part in raw_text.replace("\n", ",").split(","):
        cleaned = part.strip()
        if not cleaned:
            continue
        if cleaned.startswith("[") and "]:" in cleaned:
            h, p = cleaned[1:].split("]:", 1)
            out.append((h.strip(), int(p) if p.isdigit() else None))
        elif cleaned.count(":") == 1 and not cleaned.startswith("["):
            h, p = cleaned.split(":", 1)
            out.append((h.strip(), int(p) if p.isdigit() else None))
        else:
            out.append((cleaned, None))
    return out


def _detect_vantage() -> dict[str, bool]:
    caps = {"ipv4": False, "ipv6": False}
    for fam, key in ((socket.AF_INET, "ipv4"), (socket.AF_INET6, "ipv6")):
        try:
            with socket.socket(fam, socket.SOCK_STREAM):
                caps[key] = True
        except OSError:
            caps[key] = False
    return caps


def _resolve_host(host: str, port: int, caps: dict[str, bool]) -> list[str]:
    ips: list[str] = []
    seen: set[str] = set()
    for fam, key in ((socket.AF_INET, "ipv4"), (socket.AF_INET6, "ipv6")):
        if not caps.get(key, True):
            continue
        try:
            for _, _, _, _, sa in socket.getaddrinfo(host, port, family=fam, type=socket.SOCK_STREAM):
                ip = sa[0]
                if _network_prefix(ip) and ip not in seen:
                    seen.add(ip)
                    ips.append(ip)
        except OSError:
            pass
    return ips


def _parse_version_body(body: bytes) -> tuple[str, int | None, int | None]:
    if len(body) < 85:
        return "unknown", None, None
    ts = struct.unpack("<q", body[12:20])[0]
    agent_len, off = _read_compact_size(body, 80)
    ua = "unknown"
    height = None
    if agent_len is not None and len(body) >= off + agent_len + 4:
        ua = body[off : off + agent_len].decode("utf-8", errors="replace").strip() or "unknown"
        height = struct.unpack("<i", body[off + agent_len : off + agent_len + 4])[0]
    return ua, height, ts


def _parse_addr_body(body: bytes, default_port: int, now: int) -> list[tuple[str, int]]:
    count, off = _read_compact_size(body, 0)
    if not count:
        return []
    entry_sz = 30
    avail = max(0, (len(body) - off) // entry_sz)
    limit = min(int(count), avail, MAXIMUM_ADDR_PER_PEER)
    min_ts, max_ts = 1420070400, min(4922848000, now + 86400)
    out: list[tuple[str, int]] = []
    pos = off
    for _ in range(limit):
        ts = struct.unpack("<I", body[pos : pos + 4])[0]
        raw_ip = body[pos + 12 : pos + 28]
        raw_port = struct.unpack(">H", body[pos + 28 : pos + 30])[0]
        port = raw_port if raw_port in TARGET_PORTS else default_port
        ip_text = socket.inet_ntoa(raw_ip[12:16]) if raw_ip.startswith(b"\x00" * 10 + b"\xff\xff") else socket.inet_ntop(socket.AF_INET6, raw_ip)
        if _network_prefix(ip_text) and min_ts <= ts <= max_ts:
            out.append((ip_text, port))
        pos += entry_sz
    return out


def _probe_peer(ip_text: str, port: int, magic_hex: str, proto: int, timeout_s: float, stop_event: threading.Event | None) -> dict:
    fam = socket.AF_INET6 if ":" in ip_text else socket.AF_INET
    target = (ip_text, port, 0, 0) if fam == socket.AF_INET6 else (ip_text, port)
    rec = {
        "ip": ip_text,
        "port": port,
        "tag": _tag_for_port(port),
        "live": False,
        "latency_ms": None,
        "height": None,
        "user_agent": "unknown",
        "failure": "none",
        "discovered": [],
    }
    if stop_event and stop_event.is_set():
        rec["failure"] = "stopped"
        return rec
    t0 = time.monotonic()
    try:
        sock = socket.socket(fam, socket.SOCK_STREAM)
        sock.settimeout(timeout_s)
        with sock:
            sock.connect(target)
            now = int(time.time())
            ip_bytes = socket.inet_pton(socket.AF_INET6, ip_text) if fam == socket.AF_INET6 else (b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip_text))
            payload = (
                struct.pack("<iQq", proto, 1, now)
                + struct.pack("<Q", 1) + ip_bytes + struct.pack(">H", port)
                + struct.pack("<Q", 1) + b"\x00" * 16 + struct.pack(">H", 0)
                + struct.pack("<Q", int(time.monotonic_ns()) & 0xFFFFFFFFFFFFFFFF)
                + _encode_var_str("/chainConnect/")
                + struct.pack("<i", 0)
                + b"\x01"
            )
            sock.sendall(_build_p2p_msg(magic_hex, "version", payload))
            hdr, hdr_closed = _recv_exact(sock, 24)
            if hdr_closed or len(hdr) < 24:
                rec["failure"] = "eof_version"
                return rec
            r_magic = hdr[:4].hex()
            cmd = hdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
            length = struct.unpack("<I", hdr[16:20])[0]
            checksum = hdr[20:24]
            body, body_closed = _recv_exact(sock, min(length, 131072))
            if body_closed or len(body) != length:
                rec["failure"] = "eof_body"
                return rec
            if r_magic != magic_hex.lower() or cmd != "version":
                rec["failure"] = "bad_magic_or_cmd"
                return rec
            if _double_sha256(body)[:4] != checksum:
                rec["failure"] = "checksum_mismatch"
                return rec

            ua, height, _ts = _parse_version_body(body)
            rec["latency_ms"] = round((time.monotonic() - t0) * 1000.0, 1)
            rec["user_agent"] = ua
            rec["height"] = height
            rec["live"] = height is not None and height > 0
            if not rec["live"]:
                rec["failure"] = "no_height"
                return rec

            sock.sendall(_build_p2p_msg(magic_hex, "verack", b""))
            if stop_event and stop_event.is_set():
                return rec
            sock.sendall(_build_p2p_msg(magic_hex, "getaddr", b""))
            sock.settimeout(min(timeout_s, 1.8))
            for _ in range(3):
                if stop_event and stop_event.is_set():
                    break
                gh, gc = _recv_exact(sock, 24)
                if gc or len(gh) < 24:
                    break
                g_magic = gh[:4].hex()
                g_cmd = gh[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
                g_len = struct.unpack("<I", gh[16:20])[0]
                g_sum = gh[20:24]
                gb, gbc = _recv_exact(sock, min(g_len, 262144))
                if gbc or len(gb) != g_len:
                    break
                if g_magic != magic_hex.lower() or _double_sha256(gb)[:4] != g_sum:
                    continue
                if g_cmd == "addr" and gb:
                    rec["discovered"].extend(_parse_addr_body(gb, port, now))
    except TimeoutError:
        rec["failure"] = "timeout"
    except OSError as exc:
        rec["failure"] = f"os_error:{exc.errno or 'io'}"
    return rec


def compute_dual_anchor(bcc_height: int | None, bccx_height: int | None) -> str | None:
    if not (isinstance(bcc_height, int) and bcc_height > 0 and isinstance(bccx_height, int) and bccx_height > 0):
        return None
    raw = f"{bcc_height}:{bccx_height}".encode("utf-8")
    return hashlib.sha256(b"thebcc:dual-anchor:v1:" + raw).hexdigest()[:16]


class SessionState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.runs = 0
        self.history: deque[str] = deque(maxlen=MAX_HISTORY_RUNS)
        self.states: deque[str] = deque(maxlen=MAX_HISTORY_RUNS)
        self.anchors: dict[tuple[str, int, str, int], int] = {}

    def record_anchors(self, records: list[dict]) -> None:
        with self.lock:
            cutoff = self.runs - ANCHOR_EXPIRY_RUNS
            for k in [k for k, r in self.anchors.items() if r < cutoff or r > self.runs]:
                del self.anchors[k]
            for rec in records:
                if rec.get("live"):
                    target = next((t for t in TARGETS if t["port"] == rec["port"]), TARGETS[0])
                    self.anchors[(rec["ip"], rec["port"], target["magic"], target["protocol_version"])] = self.runs

    def anchor_seeds(self) -> list[tuple[str, int, str, int]]:
        with self.lock:
            cutoff = self.runs - ANCHOR_EXPIRY_RUNS
            return [k for k, r in self.anchors.items() if cutoff <= r <= self.runs][:4]


SESSION = SessionState()


def discover_peers(
    seed_raw: str,
    max_hops: int = 2,
    max_peers: int = 32,
    timeout_s: float = 3.0,
    workers: int = DEFAULT_WORKERS,
    stop_event: threading.Event | None = None,
    on_progress=None,
) -> dict:
    started = time.monotonic()
    caps = _detect_vantage()
    with SESSION.lock:
        SESSION.runs += 1
        run_no = SESSION.runs

    seeds = _parse_seeds(seed_raw) or _parse_seeds(DEFAULT_SEEDS)
    queue: deque[tuple[str, int, int, str, int]] = deque()
    visited: set[tuple[str, int]] = set()
    prefix_counts: dict[str, int] = {}

    def push(ip: str, port: int, hop: int, magic: str, proto: int) -> None:
        if hop > max_hops or (ip, port) in visited:
            return
        prefix = _network_prefix(ip)
        if not prefix or prefix_counts.get(prefix, 0) >= 4:
            return
        visited.add((ip, port))
        prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1
        queue.append((ip, port, hop, magic, proto))

    for ip, port, magic, proto in SESSION.anchor_seeds():
        push(ip, port, 0, magic, proto)

    for host, explicit_port in seeds:
        ports = [explicit_port] if explicit_port in TARGET_PORTS else [t["port"] for t in TARGETS]
        for port in ports:
            target = next(t for t in TARGETS if t["port"] == port)
            for ip in _resolve_host(host, port, caps):
                push(ip, port, 0, target["magic"], target["protocol_version"])

    if not queue:
        for host, port, magic, proto in FALLBACK_SEEDS:
            for ip in _resolve_host(host, port, caps):
                push(ip, port, 0, magic, proto)

    records: dict[tuple[str, int], dict] = {}
    probed = 0
    stopped = False
    pool_workers = max(1, min(workers, MAXIMUM_WORKERS))

    with ThreadPoolExecutor(max_workers=pool_workers) as pool:
        pending: dict[Future[dict], tuple[int, str, int]] = {}
        while (queue or pending) and probed < max_peers:
            if stop_event and stop_event.is_set():
                stopped = True
                for fut in pending:
                    fut.cancel()
                break

            while queue and len(pending) < pool_workers and probed + len(pending) < max_peers:
                ip, port, hop, magic, proto = queue.popleft()
                fut = pool.submit(_probe_peer, ip, port, magic, proto, timeout_s, stop_event)
                pending[fut] = (hop, magic, proto)

            if not pending:
                break

            done_futs, _ = wait(list(pending.keys()), timeout=0.25, return_when=FIRST_COMPLETED)
            for fut in done_futs:
                hop, magic, proto = pending.pop(fut)
                probed += 1
                try:
                    rec = fut.result()
                except Exception:
                    continue
                rec["hop"] = hop
                records[(rec["ip"], rec["port"])] = rec
                if not (stop_event and stop_event.is_set()) and hop + 1 <= max_hops:
                    for dip, dport in rec.get("discovered", [])[:MAXIMUM_ADDR_PER_PEER]:
                        push(dip, dport, hop + 1, magic, proto)

            if on_progress and not (stop_event and stop_event.is_set()):
                live_cnt = sum(1 for r in records.values() if r.get("live"))
                on_progress(f"Run {run_no}: probed {probed}/{max_peers} | live {live_cnt} | v4={caps['ipv4']} v6={caps['ipv6']}")

    all_recs = list(records.values())
    SESSION.record_anchors(all_recs)

    live_recs = sorted(
        [r for r in all_recs if r.get("live")],
        key=lambda r: (r.get("latency_ms") if r.get("latency_ms") is not None else 99999.0, r["ip"], r["port"]),
    )
    dead_recs = sorted(
        [r for r in all_recs if not r.get("live")],
        key=lambda r: (r["ip"], r["port"]),
    )

    bcc_heights = [r["height"] for r in live_recs if r["port"] == 9239 and isinstance(r.get("height"), int)]
    bccx_heights = [r["height"] for r in live_recs if r["port"] == 33089 and isinstance(r.get("height"), int)]
    bcc_tip = max(bcc_heights) if bcc_heights else None
    bccx_tip = max(bccx_heights) if bccx_heights else None
    anchor_id = compute_dual_anchor(bcc_tip, bccx_tip)

    rows: list[tuple[str, str, str, dict]] = []
    best_lines: list[str] = []
    all_lines: list[str] = []
    dossiers: dict[str, str] = {}

    if live_recs:
        rows.append(("# --- Live Verified Peers (BCC :9239 / BCCX :33089) ---", "best_header", "", {}))
        for r in live_recs:
            line = format_addnode(r["ip"], f"{r['tag']} {r['latency_ms']}ms h={r['height']}")
            raw = format_addnode(r["ip"])
            rows.append((line, "confirmed_line", raw, r))
            best_lines.append(line)
            all_lines.append(raw)
            dossiers[f"{r['ip']}:{r['port']}"] = (
                f"{r['ip']}:{r['port']} | {_chain_for_port(r['port'])} | LIVE | "
                f"height={r['height']} | rtt={r['latency_ms']}ms | ua={r['user_agent']} | hop={r['hop']}"
            )

    if dead_recs:
        rows.append(("# --- Unverified / Offline Peers ---", "other_header", "", {}))
        for r in dead_recs:
            line = format_addnode(r["ip"], f"{r['tag']} ({r['failure']})")
            raw = format_addnode(r["ip"])
            rows.append((line, "dead_line", raw, r))
            all_lines.append(raw)
            dossiers[f"{r['ip']}:{r['port']}"] = (
                f"{r['ip']}:{r['port']} | {_chain_for_port(r['port'])} | {r['failure']} | hop={r['hop']}"
            )

    all_lines = list(dict.fromkeys(all_lines))
    live_prefixes = {p for r in live_recs for p in (_network_prefix(r["ip"]),) if p}

    if len(live_recs) >= 2 and len(live_prefixes) >= 2:
        health = "Healthy Quorum"
    elif live_recs:
        health = "Degraded Quorum"
    else:
        health = "Isolated"

    elapsed = round(time.monotonic() - started, 1)
    stop_text = "Stopped (partial)" if stopped else "Complete"
    anchor_text = f" | anchor={anchor_id}" if anchor_id else ""
    summary = (
        f"Run {run_no}: {health} ({stop_text}) | Live: {len(live_recs)}/{len(all_recs)} | "
        f"BCC: {bcc_tip or 'n/a'} | BCCX: {bccx_tip or 'n/a'} | {elapsed}s{anchor_text}"
    )

    with SESSION.lock:
        SESSION.history.appendleft(summary)
        SESSION.states.appendleft(health)
        history = list(SESSION.history)
        states = list(SESSION.states)

    return {
        "health": health,
        "summary": summary,
        "rows": rows,
        "best_lines": best_lines,
        "all_lines": all_lines,
        "dossiers": dossiers,
        "history": history,
        "states": states,
    }


def main() -> int:
    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry(f"{WINDOW_W}x{WINDOW_H}")
    root.minsize(WINDOW_W, WINDOW_H)
    root.configure(bg=PALETTE["bg"])
    _apply_window_icon(root)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    is_win = platform.system() == "Windows"
    chrome_font = ("Segoe UI", 9, "bold italic") if is_win else ("Ubuntu", 9, "bold italic")
    mono_font = ("Consolas", 9) if is_win else ("IBM Plex Mono", 9)

    style.configure("App.TFrame", background=PALETTE["bg"])
    style.configure("App.TLabel", background=PALETTE["bg"], foreground=PALETTE["text"], font=chrome_font)
    style.configure("Title.TLabel", background=PALETTE["bg"], foreground=PALETTE["orange"], font=("Segoe UI", 12, "bold italic") if is_win else ("Ubuntu", 12, "bold italic"))
    style.configure("Status.TLabel", background=PALETTE["panel_hdr"], foreground=PALETTE["mint"], font=chrome_font, padding=(8, 4))
    style.configure("Inspector.TLabel", background=PALETTE["surface_alt"], foreground=PALETTE["muted"], font=mono_font, padding=(8, 3))
    style.configure("App.TEntry", fieldbackground=PALETTE["surface_alt"], foreground=PALETTE["text"], font=mono_font)
    style.configure("Primary.TButton", background=PALETTE["orange"], foreground=PALETTE["orange_ink"], font=chrome_font, padding=(8, 5))
    style.configure("Secondary.TButton", background=PALETTE["surface_alt"], foreground=PALETTE["text"], font=chrome_font, padding=(8, 5))

    stop_event = threading.Event()
    running = {"active": False}
    filter_var = tk.StringVar(value="ALL")
    latest = {"rows": [], "best_lines": [], "all_lines": [], "dossiers": {}, "states": []}

    status_var = tk.StringVar(value="Ready | BCC :9239 (325e6f86) & BCCX :33089 (b8087209) | Click Find Peers")
    inspector_var = tk.StringVar(value="Watch-only RAM probe. Click a peer to inspect, double-click to copy raw addnode=.")

    header = ttk.Frame(root, style="App.TFrame", padding=(8, 6, 8, 2))
    header.pack(fill="x")
    emblem = _load_brand_emblem(36)
    icon_lbl = ttk.Label(header, background=PALETTE["bg"], cursor="hand2")
    if emblem:
        icon_lbl.configure(image=emblem)
        icon_lbl._img = emblem  # type: ignore[attr-defined]
    icon_lbl.pack(side="left", padx=(0, 8))
    title_lbl = ttk.Label(header, text=APP_TITLE, style="Title.TLabel", cursor="hand2")
    title_lbl.pack(side="left")
    for w in (icon_lbl, title_lbl):
        w.bind("<Button-1>", lambda _e: webbrowser.open_new(REPO_URL))

    top = ttk.Frame(root, style="App.TFrame", padding=(8, 3, 8, 3))
    top.pack(fill="x")
    top.columnconfigure(1, weight=1)
    seed_var = tk.StringVar(value=DEFAULT_SEEDS)
    hops_var = tk.StringVar(value="2")
    peers_var = tk.StringVar(value="32")
    workers_var = tk.StringVar(value=str(DEFAULT_WORKERS))

    ttk.Label(top, text="Seeds:", style="App.TLabel").grid(row=0, column=0, sticky="w")
    seed_entry = ttk.Entry(top, textvariable=seed_var, style="App.TEntry")
    seed_entry.grid(row=0, column=1, columnspan=7, padx=(6, 0), sticky="ew")

    ttk.Label(top, text="Hops:", style="App.TLabel").grid(row=1, column=0, sticky="w", pady=(4, 0))
    ttk.Entry(top, textvariable=hops_var, style="App.TEntry", width=4).grid(row=1, column=1, sticky="w", padx=(6, 12), pady=(4, 0))
    ttk.Label(top, text="Peers:", style="App.TLabel").grid(row=1, column=2, sticky="w", pady=(4, 0))
    ttk.Entry(top, textvariable=peers_var, style="App.TEntry", width=5).grid(row=1, column=3, sticky="w", padx=(4, 12), pady=(4, 0))
    ttk.Label(top, text="Workers:", style="App.TLabel").grid(row=1, column=4, sticky="w", pady=(4, 0))
    ttk.Entry(top, textvariable=workers_var, style="App.TEntry", width=4).grid(row=1, column=5, sticky="w", padx=(4, 12), pady=(4, 0))
    ttk.Label(top, text="Chain:", style="App.TLabel").grid(row=1, column=6, sticky="e", pady=(4, 0))
    chain_combo = ttk.Combobox(top, textvariable=filter_var, values=["ALL", "BCC", "BCCX"], state="readonly", width=6)
    chain_combo.grid(row=1, column=7, sticky="w", padx=(4, 0), pady=(4, 0))

    ttk.Label(root, textvariable=status_var, style="Status.TLabel").pack(fill="x", padx=8, pady=(2, 2))
    ttk.Label(root, textvariable=inspector_var, style="Inspector.TLabel").pack(fill="x", padx=8, pady=(0, 2))

    strip = tk.Canvas(root, height=8, bg=PALETTE["surface"], highlightthickness=1, highlightbackground=PALETTE["border"])
    strip.pack(fill="x", padx=8, pady=(0, 4))

    def draw_strip(states: list[str]) -> None:
        strip.delete("all")
        w = max(1, strip.winfo_width() or (WINDOW_W - 16))
        slot = w / MAX_HISTORY_RUNS
        for i in range(MAX_HISTORY_RUNS):
            if i < len(states):
                s = states[i]
                fill = PALETTE["good_bar"] if s == "Healthy Quorum" else (PALETTE["warn_bar"] if s == "Degraded Quorum" else PALETTE["bad_bar"])
            else:
                fill = PALETTE["surface_alt"]
            strip.create_rectangle(i * slot + 1, 1, (i + 1) * slot - 1, 7, fill=fill, outline=PALETTE["border"])

    btns = ttk.Frame(root, style="App.TFrame", padding=(8, 4, 8, 8))
    btns.pack(fill="x", side="bottom")
    for c in range(4):
        btns.columnconfigure(c, weight=1, uniform="b")

    def copy_text(lines: list[str], label: str) -> None:
        root.clipboard_clear()
        if lines:
            root.clipboard_append("\n".join(lines))
            inspector_var.set(f"Copied {len(lines)} {label} lines.")
        else:
            inspector_var.set(f"No {label} lines to copy.")

    hist_box = tk.Text(root, font=("Consolas", 8) if is_win else ("IBM Plex Mono", 8), bg=PALETTE["surface"], fg=PALETTE["text"], height=4, relief="flat", padx=6, pady=3)
    hist_box.pack(fill="x", side="bottom", padx=8, pady=(0, 4))

    peer_box = tk.Text(root, font=mono_font, bg=PALETTE["surface"], fg=PALETTE["text"], wrap="none", relief="flat", padx=6, pady=4)
    peer_box.pack(fill="both", expand=True, padx=8, pady=(0, 4))
    peer_box.tag_configure("best_header", foreground=PALETTE["mint"])
    peer_box.tag_configure("other_header", foreground=PALETTE["orange"])
    peer_box.tag_configure("confirmed_line", foreground=PALETTE["mint"])
    peer_box.tag_configure("dead_line", foreground=PALETTE["dead_tag"])

    def render_rows(_event=None) -> None:
        flt = filter_var.get()
        peer_box.delete("1.0", "end")
        for line, tag, _raw, rec in latest["rows"]:  # type: ignore[attr-defined]
            if flt != "ALL" and rec and rec.get("tag") != flt:
                continue
            peer_box.insert("end", line + "\n", tag or "")

    chain_combo.bind("<<ComboboxSelected>>", render_rows)

    def on_click(_e=None) -> None:
        line = peer_box.get("insert linestart", "insert lineend").strip()
        if not line.startswith("addnode="):
            return
        addr = line.removeprefix("addnode=").split("#", 1)[0].strip().strip("[]")
        port = 33089 if "# BCCX" in line else 9239
        detail = latest["dossiers"].get(f"{addr}:{port}")  # type: ignore[attr-defined]
        if detail:
            inspector_var.set(detail)

    def on_double_click(_e=None) -> None:
        line = peer_box.get("insert linestart", "insert lineend").strip()
        if line.startswith("addnode="):
            raw = f"addnode={line.removeprefix('addnode=').split('#', 1)[0].strip()}"
            root.clipboard_clear()
            root.clipboard_append(raw)
            inspector_var.set(f"Copied {raw}")

    peer_box.bind("<ButtonRelease-1>", on_click)
    peer_box.bind("<Double-Button-1>", on_double_click)

    def stop_search() -> None:
        if running["active"]:
            stop_event.set()
            inspector_var.set("Stopping search and presenting peers found so far...")

    def _safe_int(var: tk.StringVar, default: int, lo: int, hi: int) -> int:
        try:
            return max(lo, min(hi, int(var.get().strip())))
        except ValueError:
            return default

    def start_search() -> None:
        if running["active"]:
            return
        running["active"] = True
        stop_event.clear()
        find_btn.configure(state="disabled")
        stop_btn.configure(state="normal")
        hops = _safe_int(hops_var, 2, 0, MAXIMUM_HOPS)
        peers = _safe_int(peers_var, 32, 1, MAXIMUM_PEERS)
        workers = _safe_int(workers_var, DEFAULT_WORKERS, 1, MAXIMUM_WORKERS)

        def work() -> None:
            res = discover_peers(
                seed_var.get(),
                max_hops=hops,
                max_peers=peers,
                workers=workers,
                stop_event=stop_event,
                on_progress=lambda m: root.after(0, lambda msg=m: status_var.set(msg)),
            )

            def done() -> None:
                latest.update(res)
                render_rows()
                status_var.set(res["summary"])
                hist_box.delete("1.0", "end")
                hist_box.insert("1.0", "\n".join(res["history"]))
                draw_strip(res["states"])
                find_btn.configure(state="normal")
                stop_btn.configure(state="disabled")
                running["active"] = False

            root.after(0, done)

        threading.Thread(target=work, daemon=True).start()

    find_btn = ttk.Button(btns, text="Find Peers", style="Primary.TButton", command=start_search)
    stop_btn = ttk.Button(btns, text="Stop Search", style="Secondary.TButton", state="disabled", command=stop_search)
    best_btn = ttk.Button(btns, text="Copy Best", style="Secondary.TButton", command=lambda: copy_text(list(latest["best_lines"]), "best"))  # type: ignore[arg-type]
    all_btn = ttk.Button(btns, text="Copy All", style="Secondary.TButton", command=lambda: copy_text(list(latest["all_lines"]), "all"))  # type: ignore[arg-type]
    find_btn.grid(row=0, column=0, sticky="ew", padx=(0, 4))
    stop_btn.grid(row=0, column=1, sticky="ew", padx=4)
    best_btn.grid(row=0, column=2, sticky="ew", padx=4)
    all_btn.grid(row=0, column=3, sticky="ew", padx=(4, 0))

    root.bind("<Escape>", lambda _e: stop_search())
    root.bind("<Configure>", lambda _e: draw_strip(list(latest["states"])))  # type: ignore[arg-type]
    draw_strip([])
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
