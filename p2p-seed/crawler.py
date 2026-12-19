#!/usr/bin/env python3
"""
chainConnect.network - Privacy-First Dual-Chain P2P Mesh Crawler (v1.2.1)
Targets: Original BitconnectCoin (BCC) & BitconnectX (BCCX)

Architecture & Privacy Guarantees:
- Zero external dependencies (Python 3.10+ standard library only)
- Strictly read-only P2P discovery (version -> verack -> getaddr -> addr)
- Never reads local wallet files, %APPDATA%, or RPC endpoints
- Zero residential IP retention: aggregates transport counts (IPv4/IPv6/Tor),
  protocol versions, and tip consensus in RAM before discarding all non-opt-in IPs
"""

import asyncio
import base64
import hashlib
import ipaddress
import json
import os
import random
import socket
import struct
import time
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple
from transport_probe import probe_transport_4stage, summarize_stage_probes

USER_AGENT = b"/chainConnect.network:1.2/"
OPT_IN_MARKER = "chainconnect-public"
DEBUG_PEERS = os.environ.get("CHAINCONNECT_DEBUG_PEERS", "").strip().lower() in (
    "1",
    "true",
    "yes",
)
CONNECT_TIMEOUT = 4.0
HANDSHAKE_TIMEOUT = 5.0
MAX_CONCURRENCY = 20
MAX_PEERS_PER_CHAIN = 250
ONIONCAT_PREFIX = bytes.fromhex("fd87d87eeb43")

CHAINS = {
    "BCC": {
        "name": "BitconnectCoin",
        "ticker": "BCC",
        "port": 9239,
        "magic": bytes.fromhex("325e6f86"),
        "protocol_version": 60013,
        "dns_seeds": ["chainconnect.network", "198.211.115.116", "159.65.9.178", "216.146.43.70", "74.208.43.192"],
        "static_seeds": [],
        "env_seeds": "CHAINCONNECT_SEEDS_BCC",
    },
    "BCCX": {
        "name": "BitconnectX",
        "ticker": "BCCX",
        "port": 33089,
        "magic": bytes.fromhex("b8087209"),
        "protocol_version": 60013,
        "dns_seeds": ["chainconnect.network", "198.211.115.116", "159.65.9.178", "216.146.43.70", "74.208.43.192"],
        "static_seeds": [],
        "env_seeds": "CHAINCONNECT_SEEDS_BCCX",
    },
}


def double_sha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def encode_varint(n: int) -> bytes:
    if n < 0xFD:
        return struct.pack("<B", n)
    elif n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    elif n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    else:
        return b"\xff" + struct.pack("<Q", n)


def decode_varint(buf: bytes, offset: int = 0) -> Tuple[int, int]:
    first = buf[offset]
    if first < 0xFD:
        return first, offset + 1
    elif first == 0xFD:
        return struct.unpack_from("<H", buf, offset + 1)[0], offset + 3
    elif first == 0xFE:
        return struct.unpack_from("<I", buf, offset + 1)[0], offset + 5
    else:
        return struct.unpack_from("<Q", buf, offset + 1)[0], offset + 9


def pack_net_addr(ip_str: str, port: int, services: int = 0) -> bytes:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
        if isinstance(ip_obj, ipaddress.IPv4Address):
            ip_bytes = b"\x00" * 10 + b"\xff\xff" + ip_obj.packed
        else:
            ip_bytes = ip_obj.packed
    except ValueError:
        ip_bytes = b"\x00" * 10 + b"\xff\xff" + b"\x00\x00\x00\x00"
    return struct.pack("<Q", services) + ip_bytes + struct.pack(">H", port)


def unpack_net_addr(buf: bytes, offset: int) -> Tuple[str, int, int]:
    ip_bytes = buf[offset + 8 : offset + 24]
    port = struct.unpack_from(">H", buf, offset + 24)[0]
    if ip_bytes.startswith(ONIONCAT_PREFIX):
        onion_b32 = base64.b32encode(ip_bytes[6:]).decode("ascii").lower()
        return f"{onion_b32}.onion", port, offset + 26
    ip_obj = ipaddress.IPv6Address(ip_bytes)
    ip_str = str(ip_obj.ipv4_mapped) if ip_obj.ipv4_mapped else str(ip_obj)
    return ip_str, port, offset + 26


def classify_host(host: str) -> str:
    if host.endswith(".onion"):
        return "onion"
    try:
        ip_obj = ipaddress.ip_address(host)
        return "ipv4" if isinstance(ip_obj, ipaddress.IPv4Address) else "ipv6"
    except ValueError:
        return "ipv4"


def build_message(magic: bytes, command: str, payload: bytes = b"") -> bytes:
    cmd_bytes = command.encode("ascii").ljust(12, b"\x00")
    checksum = double_sha256(payload)[:4]
    header = magic + cmd_bytes + struct.pack("<I", len(payload)) + checksum
    return header + payload


def build_version_payload(protocol_version: int, target_ip: str, target_port: int) -> bytes:
    now = int(time.time())
    nonce = random.getrandbits(64)
    payload = bytearray()
    payload += struct.pack("<i", protocol_version)
    payload += struct.pack("<Q", 0)
    payload += struct.pack("<q", now)
    payload += pack_net_addr(target_ip, target_port, services=0)
    payload += pack_net_addr("0.0.0.0", 0, services=0)
    payload += struct.pack("<Q", nonce)
    payload += encode_varint(len(USER_AGENT)) + USER_AGENT
    payload += struct.pack("<i", 0)
    payload += struct.pack("<?", False)
    return bytes(payload)


def parse_version_payload(payload: bytes) -> Dict:
    version, services, timestamp = struct.unpack_from("<iQq", payload, 0)
    offset = 20 + 26 + 26 + 8
    subver_len, offset = decode_varint(payload, offset)
    subver = payload[offset : offset + subver_len].decode("utf-8", errors="replace")
    offset += subver_len
    start_height = 0
    if len(payload) >= offset + 4:
        start_height = struct.unpack_from("<i", payload, offset)[0]
    return {
        "protocol_version": version,
        "services": services,
        "timestamp": timestamp,
        "subver": subver,
        "start_height": start_height,
    }


def parse_addr_payload(payload: bytes) -> List[Tuple[str, int]]:
    peers: List[Tuple[str, int]] = []
    if not payload:
        return peers
    count, offset = decode_varint(payload, 0)
    count = min(count, 1000)
    for _ in range(count):
        if len(payload) < offset + 30:
            break
        offset += 4
        host_str, port, offset = unpack_net_addr(payload, offset)
        if port <= 0:
            continue
        if host_str.endswith(".onion"):
            peers.append((host_str, port))
            continue
        try:
            ip_obj = ipaddress.ip_address(host_str)
            if ip_obj.is_global:
                peers.append((host_str, port))
        except ValueError:
            continue
    return peers


async def read_exact(reader: asyncio.StreamReader, n: int) -> bytes:
    return await asyncio.wait_for(reader.readexactly(n), timeout=HANDSHAKE_TIMEOUT)


async def read_message(reader: asyncio.StreamReader, expected_magic: bytes) -> Tuple[str, bytes]:
    header = await read_exact(reader, 24)
    magic = header[:4]
    if magic != expected_magic:
        raise ValueError(f"MAGIC_MISMATCH:{magic.hex()}")
    command = header[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
    length = struct.unpack("<I", header[16:20])[0]
    checksum = header[20:24]
    if length > 2_000_000:
        raise ValueError(f"OVERSIZED:{length}")
    payload = await read_exact(reader, length) if length > 0 else b""
    if double_sha256(payload)[:4] != checksum:
        raise ValueError("CHECKSUM_FAIL")
    return command, payload


def log_debug(chain_ticker: str, ip: str, port: int, reason: str) -> None:
    if DEBUG_PEERS:
        print(f"[dbg:{chain_ticker}] {ip}:{port} -> {reason}", flush=True)


async def probe_peer(
    chain_cfg: Dict, ip: str, port: int, sem: asyncio.Semaphore, diag: Counter
) -> Optional[Tuple[Dict, List[Tuple[str, int]]]]:
    ticker = chain_cfg["ticker"]
    if ip.endswith(".onion"):
        return None
    async with sem:
        writer = None
        start_ms = time.perf_counter()
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(ip, port), timeout=CONNECT_TIMEOUT
            )
        except asyncio.TimeoutError:
            diag["connect_timeout"] += 1
            log_debug(ticker, ip, port, "connect_timeout")
            return None
        except OSError as e:
            diag["connect_refused_or_err"] += 1
            log_debug(ticker, ip, port, f"connect_err({e.errno}): {e.strerror}")
            return None

        try:
            latency_ms = round((time.perf_counter() - start_ms) * 1000, 1)
            ver_payload = build_version_payload(chain_cfg["protocol_version"], ip, port)
            writer.write(build_message(chain_cfg["magic"], "version", ver_payload))
            await writer.drain()

            peer_info: Optional[Dict] = None
            discovered: List[Tuple[str, int]] = []
            got_verack = False
            sent_getaddr = False

            deadline = time.monotonic() + HANDSHAKE_TIMEOUT
            while time.monotonic() < deadline:
                cmd, payload = await read_message(reader, chain_cfg["magic"])
                if cmd == "version":
                    parsed = parse_version_payload(payload)
                    peer_info = {
                        "ip": ip,
                        "port": port,
                        "transport": classify_host(ip),
                        "latency_ms": latency_ms,
                        **parsed,
                    }
                    writer.write(build_message(chain_cfg["magic"], "verack"))
                    writer.write(build_message(chain_cfg["magic"], "getaddr"))
                    await writer.drain()
                    sent_getaddr = True
                elif cmd == "verack":
                    got_verack = True
                elif cmd == "addr":
                    discovered.extend(parse_addr_payload(payload))
                    if peer_info and got_verack:
                        break
                elif cmd == "ping" and len(payload) == 8:
                    writer.write(build_message(chain_cfg["magic"], "pong", payload))
                    await writer.drain()

                if peer_info and got_verack and sent_getaddr and discovered:
                    break

            if peer_info:
                diag["ok"] += 1
                log_debug(
                    ticker,
                    ip,
                    port,
                    f"ok height={peer_info['start_height']} subver={peer_info['subver']!r}",
                )
                return peer_info, discovered
            diag["no_version"] += 1
            log_debug(ticker, ip, port, "no_version")
            return None
        except asyncio.TimeoutError:
            diag["handshake_timeout"] += 1
            log_debug(ticker, ip, port, "handshake_timeout")
            return None
        except ValueError as e:
            msg = str(e)
            if msg.startswith("MAGIC_MISMATCH"):
                diag["magic_mismatch"] += 1
            elif msg == "CHECKSUM_FAIL":
                diag["checksum_fail"] += 1
            else:
                diag["protocol_error"] += 1
            log_debug(ticker, ip, port, msg)
            return None
        except Exception as e:
            diag["other_error"] += 1
            log_debug(ticker, ip, port, f"other_error: {type(e).__name__}: {e}")
            return None
        finally:
            if writer is not None:
                try:
                    writer.close()
                    await writer.wait_closed()
                except Exception:
                    pass


def parse_seed_entry(entry: str, default_port: int) -> Tuple[str, int]:
    host = entry.strip()
    port = default_port
    if host.startswith("[") and "]:" in host:
        h_part, p_part = host[1:].split("]:", 1)
        return h_part, int(p_part)
    if ":" in host and host.count(":") == 1:
        h_part, p_part = host.split(":", 1)
        if p_part.isdigit():
            return h_part, int(p_part)
    return host, port


def resolve_seeds(chain_cfg: Dict) -> Set[Tuple[str, int]]:
    seeds: Set[Tuple[str, int]] = set()
    default_port = chain_cfg["port"]

    for ip in chain_cfg["static_seeds"]:
        seeds.add(parse_seed_entry(ip, default_port))

    env_val = os.environ.get(chain_cfg.get("env_seeds", ""), "").strip()
    if env_val:
        for item in env_val.split(","):
            if item.strip():
                seeds.add(parse_seed_entry(item, default_port))

    for host in chain_cfg["dns_seeds"]:
        try:
            infos = socket.getaddrinfo(host, default_port, type=socket.SOCK_STREAM)
            for info in infos:
                seeds.add((info[4][0], default_port))
        except socket.gaierror:
            continue

    return seeds


async def crawl_chain(chain_key: str, chain_cfg: Dict) -> Tuple[Dict, Dict[str, int]]:
    to_visit: Set[Tuple[str, int]] = resolve_seeds(chain_cfg)
    visited: Set[Tuple[str, int]] = set()
    discovered_onion: Set[Tuple[str, int]] = set()
    reachable: List[Dict] = []
    diag: Counter = Counter()
    sem = asyncio.Semaphore(MAX_CONCURRENCY)

    while to_visit and len(visited) < MAX_PEERS_PER_CHAIN:
        batch = []
        while to_visit and len(batch) < MAX_CONCURRENCY and len(visited) < MAX_PEERS_PER_CHAIN:
            target = to_visit.pop()
            if target[0].endswith(".onion"):
                discovered_onion.add(target)
                continue
            if target not in visited:
                visited.add(target)
                batch.append(target)

        if not batch:
            break

        results = await asyncio.gather(
            *(probe_peer(chain_cfg, ip, port, sem, diag) for ip, port in batch)
        )
        for res in results:
            if res is None:
                continue
            peer_info, new_peers = res
            reachable.append(peer_info)
            for np in new_peers:
                if np[0].endswith(".onion"):
                    discovered_onion.add(np)
                elif np not in visited:
                    to_visit.add(np)

    heights = [p["start_height"] for p in reachable if p["start_height"] > 0]
    height_counts = Counter(heights)
    consensus_height = height_counts.most_common(1)[0][0] if heights else 0
    best_height = max(heights) if heights else 0
    height_distribution = {str(h): cnt for h, cnt in height_counts.most_common(5)}

    protocol_versions = {
        str(pv): cnt
        for pv, cnt in Counter(p["protocol_version"] for p in reachable).most_common()
    }
    client_versions = dict(
        Counter(p["subver"].strip("/") for p in reachable if p.get("subver")).most_common()
    )

    transport_breakdown = {
        "ipv4_reachable": sum(1 for p in reachable if p.get("transport") == "ipv4"),
        "ipv6_reachable": sum(1 for p in reachable if p.get("transport") == "ipv6"),
        "onion_advertised": len(discovered_onion),
    }

    public_opt_in_peers = []
    for p in reachable:
        if OPT_IN_MARKER in p.get("subver", "").lower():
            public_opt_in_peers.append(
                {
                    "ip": p["ip"],
                    "port": p["port"],
                    "transport": p.get("transport", "ipv4"),
                    "protocol_version": p["protocol_version"],
                    "subver": p["subver"],
                    "start_height": p["start_height"],
                    "latency_ms": p["latency_ms"],
                }
            )

    public_opt_in_peers.sort(
        key=lambda p: (
            0 if p["start_height"] >= consensus_height else 1,
            p["latency_ms"],
        )
    )

    total_probed = len(visited)
    total_reachable = len(reachable)

    reachable.clear()
    visited.clear()
    discovered_onion.clear()

    magic_hex = chain_cfg["magic"].hex()
    proto_ver = int(chain_cfg["protocol_version"])
    port = int(chain_cfg["port"])
    probe_hosts = list(dict.fromkeys(chain_cfg.get("dns_seeds", [])))

    stage_records = [
        probe_transport_4stage(
            host=host,
            port=port,
            magic_hex=magic_hex,
            protocol_version=proto_ver,
            timeout=2.5,
        )
        for host in probe_hosts
    ]
    stage_summary = summarize_stage_probes(stage_records)

    return (
        {
            "name": chain_cfg["name"],
            "ticker": chain_cfg["ticker"],
            "port": chain_cfg["port"],
            "protocol_version": chain_cfg["protocol_version"],
            "magic": chain_cfg["magic"].hex(),
            "probed_count": total_probed,
            "reachable_count": total_reachable,
            "consensus_height": consensus_height,
            "best_height": best_height,
            "height_distribution": height_distribution,
            "transport_breakdown": transport_breakdown,
            "protocol_versions": protocol_versions,
            "client_versions": client_versions,
            "public_opt_in_peers": public_opt_in_peers,
            "stage_summary": stage_summary,
        },
        dict(diag),
    )



async def main() -> None:
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (bcc_res, bcc_diag), (bccx_res, bccx_diag) = await asyncio.gather(
        crawl_chain("BCC", CHAINS["BCC"]),
        crawl_chain("BCCX", CHAINS["BCCX"]),
    )

    snapshot = {
        "service": "chainConnect.network",
        "version": "1.2.1",
        "privacy_policy": "Zero non-opt-in IP retention. Public listing requires uacomment=chainconnect-public.",
        "generated_at_utc": timestamp,
        "chains": {
            "BCC": bcc_res,
            "BCCX": bccx_res,
        },
    }


    base_dir = os.path.dirname(os.path.abspath(__file__))

    with open(os.path.join(base_dir, "peers.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, indent=2)
        f.write("\n")

    lines = [
        f"# chainConnect.network - Verified Active Seed Endpoints ({timestamp})",
        "# Paste into bitconnect.conf or bitconnectx.conf",
        "# Node operators: add `uacomment=chainconnect-public` to opt into public listing.",
        "",
        "# --- Original BitconnectCoin (BCC) ---",
        "addnode=chainconnect.network",
    ]
    for p in bcc_res["public_opt_in_peers"]:
        host = f"[{p['ip']}]" if ":" in p["ip"] else p["ip"]
        lines.append(f"addnode={host}:{p['port']}")

    lines.extend([
        "",
        "# --- BitconnectX (BCCX) ---",
        "addnode=chainconnect.network",
    ])
    for p in bccx_res["public_opt_in_peers"]:
        host = f"[{p['ip']}]" if ":" in p["ip"] else p["ip"]
        lines.append(f"addnode={host}:{p['port']}")

    with open(os.path.join(base_dir, "nodes.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    print(
        f"[{timestamp}] Crawl complete - "
        f"BCC: {bcc_res['reachable_count']}/{bcc_res['probed_count']} reachable (tip {bcc_res['consensus_height']}) diag={bcc_diag} | "
        f"BCCX: {bccx_res['reachable_count']}/{bccx_res['probed_count']} reachable (tip {bccx_res['consensus_height']}) diag={bccx_diag}"
    )


if __name__ == "__main__":
    asyncio.run(main())
