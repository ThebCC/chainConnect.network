import hashlib
import os
import socket
import struct
import time
import errno
from typing import Any, Dict, List, Optional, Tuple


def resolve_dual_stack(host: str, port: int, timeout: float = 2.0) -> Tuple[str, List[str], List[str]]:
    """Stage 1: DNS resolution split into A (IPv4) and AAAA (IPv6) candidates."""
    ipv4_addrs: List[str] = []
    ipv6_addrs: List[str] = []
    try:
        infos = socket.getaddrinfo(host, port, socket.AF_UNSPEC, socket.SOCK_STREAM)
    except socket.gaierror as exc:
        err = (exc.strerror or str(exc)).lower()
        if "not known" in err or "nodename" in err or "nxdomain" in err:
            return "nxdomain", [], []
        return "dns_error", [], []
    except TimeoutError:
        return "timeout", [], []

    for family, _, _, _, sockaddr in infos:
        ip = sockaddr[0].split("%", 1)[0]
        if family == socket.AF_INET and ip not in ipv4_addrs:
            ipv4_addrs.append(ip)
        elif family == socket.AF_INET6 and ip not in ipv6_addrs:
            ipv6_addrs.append(ip)

    if not ipv4_addrs and not ipv6_addrs:
        return "no_record", [], []
    return "ok", ipv4_addrs, ipv6_addrs


def _tcp_probe_one(family: int, ip: str, port: int, timeout: float) -> Tuple[str, Optional[socket.socket]]:
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        addr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
        sock.connect(addr)
        return "open", sock
    except TimeoutError:
        return "timeout", None
    except OSError as exc:
        code = getattr(exc, "winerror", None) or exc.errno
        econnrefused = getattr(errno, "ECONNREFUSED", 111)
        enetunreach = getattr(errno, "ENETUNREACH", 101)
        if code in (111, 10061, econnrefused):
            return "refused", None
        if code in (101, 10101, 1231, enetunreach):
            return "unroutable", None
        return "err", None
    finally:
        try:
            sock.close()
        except OSError:
            pass


def probe_transport_4stage(
    host: str,
    port: int,
    magic_hex: str,
    protocol_version: int = 60013,
    timeout: float = 2.5,
) -> Dict[str, Any]:
    """
    Returns:
      dns_status: ok | nxdomain | no_record | timeout | dns_error
      ipv4_probe: open | refused | timeout | unroutable | err | skipped_no_addr
      ipv6_probe: open | refused | timeout | unroutable | err | runner_no_ipv6 | skipped_no_addr
      handshake:  ok | magic_mismatch | eof | protocol_timeout | err | skipped
    """
    record: Dict[str, Any] = {
        "dns_status": "pending",
        "ipv4_probe": "skipped_no_addr",
        "ipv6_probe": "skipped_no_addr",
        "handshake": "skipped",
        "transport_used": None,
        "latency_ms": None,
    }

    dns_status, v4_list, v6_list = resolve_dual_stack(host, port, timeout=min(timeout, 2.0))
    record["dns_status"] = dns_status
    if dns_status != "ok":
        return record

    start = time.monotonic()
    connected_sock: Optional[socket.socket] = None
    transport_used: Optional[str] = None

    if v4_list:
        v4_state = "skipped_no_addr"
        for ip in v4_list[:2]:
            state, sock = _tcp_probe_one(socket.AF_INET, ip, port, timeout)
            v4_state = state
            if sock is not None:
                connected_sock = sock
                transport_used = "ipv4"
                break
        record["ipv4_probe"] = v4_state

    if v6_list:
        v6_state = "skipped_no_addr"
        for ip in v6_list[:2]:
            state, sock = _tcp_probe_one(socket.AF_INET6, ip, port, timeout)
            if state == "unroutable" and connected_sock is None:
                v6_state = "runner_no_ipv6"
            else:
                v6_state = state
            if sock is not None and connected_sock is None:
                connected_sock = sock
                transport_used = "ipv6"
                break
        record["ipv6_probe"] = v6_state

    if connected_sock is None:
        return record

    record["transport_used"] = transport_used
    record["latency_ms"] = round((time.monotonic() - start) * 1000.0, 1)

    magic = bytes.fromhex(magic_hex)
    payload = (
        struct.pack("<iQQ", protocol_version, 1, int(time.time()))
        + (b"\x00" * 26)
        + (b"\x00" * 26)
        + os.urandom(8)
        + b"\x00"
        + struct.pack("<i", 0)
        + b"\x00"
    )
    checksum = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    msg = magic + b"version\x00\x00\x00\x00\x00" + struct.pack("<I", len(payload)) + checksum + payload

    try:
        connected_sock.sendall(msg)
        hdr = connected_sock.recv(24)
        if not hdr:
            record["handshake"] = "eof"
        elif len(hdr) < 4:
            record["handshake"] = "err"
        elif hdr[:4] != magic:
            record["handshake"] = "magic_mismatch"
        else:
            record["handshake"] = "ok"
    except TimeoutError:
        record["handshake"] = "protocol_timeout"
    except OSError:
        record["handshake"] = "err"
    finally:
        try:
            connected_sock.close()
        except OSError:
            pass

    return record


def summarize_stage_probes(records: List[Dict[str, Any]]) -> Dict[str, int]:
    summary = {
        "dns_ok": 0,
        "dns_failed": 0,
        "ipv4_open": 0,
        "ipv4_timeout": 0,
        "ipv4_refused": 0,
        "ipv6_open": 0,
        "ipv6_runner_no_ipv6": 0,
        "ipv6_timeout": 0,
        "handshake_ok": 0,
        "handshake_eof": 0,
        "handshake_magic_mismatch": 0,
        "handshake_protocol_timeout": 0,
    }
    for r in records:
        dns = r.get("dns_status")
        if dns == "ok":
            summary["dns_ok"] += 1
        elif dns in ("nxdomain", "no_record", "timeout", "dns_error"):
            summary["dns_failed"] += 1

        v4 = r.get("ipv4_probe")
        if v4 == "open":
            summary["ipv4_open"] += 1
        elif v4 == "timeout":
            summary["ipv4_timeout"] += 1
        elif v4 == "refused":
            summary["ipv4_refused"] += 1

        v6 = r.get("ipv6_probe")
        if v6 == "open":
            summary["ipv6_open"] += 1
        elif v6 == "runner_no_ipv6":
            summary["ipv6_runner_no_ipv6"] += 1
        elif v6 == "timeout":
            summary["ipv6_timeout"] += 1

        hs = r.get("handshake")
        if hs == "ok":
            summary["handshake_ok"] += 1
        elif hs == "eof":
            summary["handshake_eof"] += 1
        elif hs == "magic_mismatch":
            summary["handshake_magic_mismatch"] += 1
        elif hs == "protocol_timeout":
            summary["handshake_protocol_timeout"] += 1
    return summary