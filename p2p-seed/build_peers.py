#!/usr/bin/env python3
"""
chainConnect.network — Binary peers.dat Generator for BCC & BCCX (v1.0)

Reads `p2p-seed/peers.json` (plus the canonical `chainconnect.network` anchor)
and serializes legacy Bitcoin/PPCoin `CAddrMan` binary files:
  - p2p-seed/peers-bcc.dat   (magic: 32 5e 6f 86, port: 9239)
  - p2p-seed/peers-bccx.dat  (magic: b8 08 72 09, port: 33089)

Privacy Guarantee:
- Uses ONLY `chainconnect.network` and explicitly opted-in `public_opt_in_peers`
  (`uacomment=chainconnect-public`) from `peers.json`.
- Zero external dependencies (Python 3.10+ standard library only).
"""

import hashlib
import ipaddress
import json
import socket
import struct
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PEERS_JSON_PATH = SCRIPT_DIR / "peers.json"

ADDRMAN_NEW_BUCKET_COUNT = 256
ADDRMAN_TRIED_BUCKET_COUNT = 64
NODE_NETWORK = 1

CHAINS = {
    "BCC": {
        "magic": bytes.fromhex("325e6f86"),
        "port": 9239,
        "output": SCRIPT_DIR / "peers-bcc.dat",
    },
    "BCCX": {
        "magic": bytes.fromhex("b8087209"),
        "port": 33089,
        "output": SCRIPT_DIR / "peers-bccx.dat",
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


def ip_to_16bytes(ip_str: str) -> bytes:
    addr = ipaddress.ip_address(ip_str)
    if isinstance(addr, ipaddress.IPv4Address):
        return b"\x00" * 10 + b"\xff\xff" + addr.packed
    return addr.packed


def serialize_cservice(ip_str: str, port: int) -> bytes:
    return ip_to_16bytes(ip_str) + struct.pack(">H", port)


def serialize_caddress(ip_str: str, port: int, timestamp: int, services: int = NODE_NETWORK) -> bytes:
    return (
        struct.pack("<I", timestamp)
        + struct.pack("<Q", services)
        + serialize_cservice(ip_str, port)
    )


def serialize_caddrinfo(ip_str: str, port: int, timestamp: int, services: int = NODE_NETWORK) -> bytes:
    caddr = serialize_caddress(ip_str, port, timestamp, services)
    source = serialize_cservice("127.0.0.1", 0)
    meta = struct.pack("<qii?", timestamp, 0, 1, False)
    return caddr + source + meta


def resolve_seed_endpoints(chain_data: Dict, default_port: int) -> List[Tuple[str, int]]:
    endpoints: List[Tuple[str, int]] = []
    seen = set()

    candidates = ["chainconnect.network"]
    for peer in chain_data.get("public_opt_in_peers", []):
        if isinstance(peer, str):
            candidates.append(peer)
        elif isinstance(peer, dict) and peer.get("ip"):
            port = int(peer.get("port", default_port))
            host = f"[{peer['ip']}]:{port}" if ":" in peer["ip"] else f"{peer['ip']}:{port}"
            candidates.append(host)
        elif isinstance(peer, dict) and peer.get("address"):
            candidates.append(peer["address"])

    for entry in candidates:
        host = entry.strip()
        port = default_port
        if host.startswith("[") and "]:" in host:
            h_part, p_part = host[1:].split("]:", 1)
            host, port = h_part, int(p_part)
        elif ":" in host and host.count(":") == 1:
            h_part, p_part = host.split(":", 1)
            if p_part.isdigit():
                host, port = h_part, int(p_part)

        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            for info in infos:
                ip_str = info[4][0]
                key = (ip_str, port)
                if key not in seen:
                    seen.add(key)
                    endpoints.append(key)
        except socket.gaierror:
            continue

    return endpoints


def build_peers_dat(chain_key: str, cfg: Dict, chain_data: Dict, timestamp: int) -> bytes:
    endpoints = resolve_seed_endpoints(chain_data, cfg["port"])
    n_key = hashlib.sha256(f"chainConnect.network:{chain_key}:addrman".encode("utf-8")).digest()

    buf = bytearray()
    buf += cfg["magic"]
    buf += struct.pack("<BB", 1, 32)
    buf += n_key

    n_new = len(endpoints)
    n_tried = 0
    n_ubuckets = ADDRMAN_NEW_BUCKET_COUNT ^ (1 << 30)
    buf += struct.pack("<iii", n_new, n_tried, n_ubuckets)

    for ip_str, port in endpoints:
        buf += serialize_caddrinfo(ip_str, port, timestamp)

    for ip_str, port in endpoints:
        bucket = (
            int.from_bytes(hashlib.sha256(f"{ip_str}:{port}".encode()).digest()[:2], "little")
            % ADDRMAN_NEW_BUCKET_COUNT
        )
        buf += encode_varint(1)
        buf += struct.pack("<i", bucket)

    for _ in range(ADDRMAN_TRIED_BUCKET_COUNT):
        buf += encode_varint(0)

    buf += double_sha256(bytes(buf))
    return bytes(buf)


def main() -> None:
    if not PEERS_JSON_PATH.exists():
        raise FileNotFoundError(f"Missing {PEERS_JSON_PATH}; run crawler.py first.")

    with PEERS_JSON_PATH.open("r", encoding="utf-8") as f:
        manifest = json.load(f)

    gen_str = manifest.get("generated_at_utc", "")
    try:
        dt = datetime.strptime(gen_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        timestamp = int(dt.timestamp())
    except ValueError:
        timestamp = int(datetime.now(timezone.utc).timestamp())

    chains_block = manifest.get("chains", {})
    for chain_key, cfg in CHAINS.items():
        chain_data = chains_block.get(chain_key, {})
        blob = build_peers_dat(chain_key, cfg, chain_data, timestamp)
        cfg["output"].write_bytes(blob)
        print(f"[+] Wrote {cfg['output'].name} ({len(blob)} bytes, magic={cfg['magic'].hex()})")


if __name__ == "__main__":
    main()
