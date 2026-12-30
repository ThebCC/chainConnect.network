#!/usr/bin/env python3
"""
chainConnect.network — Lightweight Zero-Dependency DNS Seeder
Reads opt-in clearnet peers from ../p2p-seed/peers.json and answers DNS A / AAAA queries
for BitconnectCoin (BCC) and BitconnectX (BCCX) seed subdomains.
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import random
import socket
import struct
import time
from pathlib import Path

DEFAULT_NODES_JSON = Path(__file__).resolve().parent.parent / "p2p-seed" / "peers.json"
DEFAULT_TTL = 60
MAX_ANSWERS = 8


def _parse_qname(packet: bytes, offset: int = 12) -> tuple[str, int]:
    labels: list[str] = []
    pos = offset
    n = len(packet)
    while pos < n:
        length = packet[pos]
        if length == 0:
            pos += 1
            break
        if (length & 0xC0) == 0xC0:
            pos += 2
            break
        pos += 1
        if pos + length > n:
            raise ValueError("Truncated DNS QNAME")
        labels.append(packet[pos : pos + length].decode("ascii", errors="ignore").lower())
        pos += length
    return ".".join(labels), pos


def _host_of(address: str) -> str:
    """Host part of "1.2.3.4:9239", "[2001:db8::1]:9239" or a bare address."""
    address = address.strip()
    if address.startswith("["):
        return address[1:].split("]")[0]
    return address.split(":")[0] if address.count(":") == 1 else address


def _load_clearnet_ips(nodes_path: Path, chain_filter: str | None = None) -> tuple[list[str], list[str]]:
    """Return (ipv4_list, ipv6_list) of opt-in clearnet nodes in peers.json."""
    if not nodes_path.exists():
        return [], []
    try:
        raw = json.loads(nodes_path.read_text(encoding="utf-8"))
    except Exception:
        return [], []

    entries: list[dict] = []
    if isinstance(raw, dict) and isinstance(raw.get("chains"), dict):
        for ticker, data in raw["chains"].items():
            if chain_filter is None or ticker.lower() == chain_filter.lower():
                entries.extend({"ip": _host_of(str(p))} for p in data.get("public_opt_in_peers", []))
    elif isinstance(raw, dict):
        if chain_filter and chain_filter in raw and isinstance(raw[chain_filter], list):
            entries.extend(raw[chain_filter])
        elif "nodes" in raw and isinstance(raw["nodes"], list):
            entries.extend(raw["nodes"])
        else:
            for key, val in raw.items():
                if isinstance(val, list):
                    if chain_filter is None or key.lower() == chain_filter.lower():
                        entries.extend(val)
    elif isinstance(raw, list):
        entries.extend(raw)

    ipv4s: list[str] = []
    ipv6s: list[str] = []
    for item in entries:
        if isinstance(item, str):
            host = item.split(":")[0].strip("[]")
            chain = ""
            online = True
        elif isinstance(item, dict):
            raw_addr = str(item.get("ip") or item.get("host") or item.get("address") or "").strip()
            host = _host_of(raw_addr)
            chain = str(item.get("chain") or item.get("coin") or item.get("network") or "").lower()
            online = bool(item.get("online", item.get("reachable", True)))
        else:
            continue

        if not host or host.endswith(".onion") or not online:
            continue
        if chain_filter and chain and chain != chain_filter.lower():
            continue

        try:
            ip_obj = ipaddress.ip_address(host)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_unspecified:
                continue
            if ip_obj.version == 4 and host not in ipv4s:
                ipv4s.append(host)
            elif ip_obj.version == 6 and host not in ipv6s:
                ipv6s.append(host)
        except ValueError:
            continue

    return ipv4s, ipv6s


def _build_dns_response(query: bytes, nodes_path: Path, ttl: int = DEFAULT_TTL) -> bytes | None:
    if len(query) < 17:
        return None

    tx_id = query[:2]
    flags = struct.unpack("!H", query[2:4])[0]
    qdcount = struct.unpack("!H", query[4:6])[0]
    if qdcount < 1:
        return None

    try:
        qname, end_qname = _parse_qname(query, 12)
    except ValueError:
        return None

    if end_qname + 4 > len(query):
        return None

    qtype, qclass = struct.unpack("!HH", query[end_qname : end_qname + 4])
    question_section = query[12 : end_qname + 4]

    # Detect optional coin prefix (e.g. bcc.seed... vs bccx.seed...)
    chain_filter: str | None = None
    if qname.startswith("bccx."):
        chain_filter = "bccx"
    elif qname.startswith("bcc."):
        chain_filter = "bcc"

    ipv4s, ipv6s = _load_clearnet_ips(nodes_path, chain_filter=chain_filter)
    answers = bytearray()
    ancount = 0

    if qclass == 1 and qtype == 1 and ipv4s:  # IN A
        chosen = random.sample(ipv4s, min(MAX_ANSWERS, len(ipv4s)))
        for ip_str in chosen:
            rdata = socket.inet_pton(socket.AF_INET, ip_str)
            answers += b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, ttl, len(rdata)) + rdata
            ancount += 1
    elif qclass == 1 and qtype == 28 and ipv6s:  # IN AAAA
        chosen = random.sample(ipv6s, min(MAX_ANSWERS, len(ipv6s)))
        for ip_str in chosen:
            rdata = socket.inet_pton(socket.AF_INET6, ip_str)
            answers += b"\xc0\x0c" + struct.pack("!HHIH", 28, 1, ttl, len(rdata)) + rdata
            ancount += 1

    # QR=1 (Response), AA=1 (Authoritative), RD copied from query, RCODE=0 (NOERROR)
    rd = flags & 0x0100
    resp_flags = 0x8400 | rd
    header = tx_id + struct.pack("!HHHHH", resp_flags, 1, ancount, 0, 0)
    return header + question_section + bytes(answers)


def run_seeder(bind_host: str, bind_port: int, nodes_path: Path, ttl: int) -> None:
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((bind_host, bind_port))
    print(f"[chainConnect DNS Seeder] Listening on {bind_host}:{bind_port} (source: {nodes_path})")

    cached_at = 0.0
    while True:
        try:
            packet, addr = sock.recvfrom(512)
            now = time.monotonic()
            if now - cached_at > 30.0:
                cached_at = now
            reply = _build_dns_response(packet, nodes_path=nodes_path, ttl=ttl)
            if reply is not None:
                sock.sendto(reply, addr)
        except KeyboardInterrupt:
            print("\n[chainConnect DNS Seeder] Shutting down.")
            break
        except Exception as exc:
            print(f"[chainConnect DNS Seeder] Warning: {exc}")


def main() -> None:
    parser = argparse.ArgumentParser(description="chainConnect.network UDP DNS Seeder")
    parser.add_argument("--host", default="0.0.0.0", help="Bind IP address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=5353, help="Bind UDP port (default: 5353; use 53 for production)")
    parser.add_argument("--nodes", type=Path, default=DEFAULT_NODES_JSON, help="Path to p2p-seed/peers.json")
    parser.add_argument("--ttl", type=int, default=DEFAULT_TTL, help="DNS answer TTL in seconds (default: 60)")
    args = parser.parse_args()
    run_seeder(args.host, args.port, args.nodes, args.ttl)


if __name__ == "__main__":
    main()
