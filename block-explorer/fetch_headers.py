#!/usr/bin/env python3
"""
Zero-dependency P2P header crawler for BCC and BCCX.
Connects only to public endpoints; never reads blk0001.dat or wallet.dat.
"""

import argparse
import hashlib
import json
import os
import socket
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

CHAINS = {
    "BCC": {
        "magic": bytes.fromhex("325e6f86"),
        "port": 9239,
        "protocol_version": 60013,
        "user_agent": "/chainConnect-explorer:0.1/",
    },
    "BCCX": {
        "magic": bytes.fromhex("b8087209"),
        "port": 33089,
        "protocol_version": 60013,
        "user_agent": "/chainConnect-explorer:0.1/",
    },
}

DEFAULT_HOSTS = ["chainconnect.network", "144.202.27.52"]


def dsha256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def encode_varint(n: int) -> bytes:
    if n < 0xFD:
        return struct.pack("<B", n)
    if n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def read_varint(buf: bytes, offset: int) -> Tuple[int, int]:
    first = buf[offset]
    if first < 0xFD:
        return first, offset + 1
    if first == 0xFD:
        return struct.unpack_from("<H", buf, offset + 1)[0], offset + 3
    if first == 0xFE:
        return struct.unpack_from("<I", buf, offset + 1)[0], offset + 5
    return struct.unpack_from("<Q", buf, offset + 1)[0], offset + 9


def encode_varstr(s: str) -> bytes:
    raw = s.encode("utf-8")
    return encode_varint(len(raw)) + raw


def make_msg(magic: bytes, command: str, payload: bytes) -> bytes:
    cmd = command.encode("ascii").ljust(12, b"\x00")
    checksum = dsha256(payload)[:4]
    return magic + cmd + struct.pack("<I", len(payload)) + checksum + payload


def build_version_payload(proto_ver: int, port: int, ip: str, user_agent: str) -> bytes:
    now = int(time.time())
    services = 1
    addr_recv = struct.pack("<Q16sH", services, b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip), port)
    addr_from = struct.pack("<Q16sH", services, b"\x00" * 10 + b"\xff\xff\x7f\x00\x00\x01", port)
    nonce = os.urandom(8)
    return (
        struct.pack("<iQq", proto_ver, services, now)
        + addr_recv
        + addr_from
        + nonce
        + encode_varstr(user_agent)
        + struct.pack("<iB", 0, 0)
    )


def build_getheaders_payload(proto_ver: int, locator_hashes: List[bytes], stop_hash: bytes = b"\x00" * 32) -> bytes:
    body = struct.pack("<I", proto_ver) + encode_varint(len(locator_hashes))
    for h in locator_hashes:
        body += h
    return body + stop_hash


def recv_exact(sock: socket.socket, n: int) -> bytes:
    chunks = []
    rem = n
    while rem > 0:
        chunk = sock.recv(rem)
        if not chunk:
            raise EOFError("Socket closed during read")
        chunks.append(chunk)
        rem -= len(chunk)
    return b"".join(chunks)


def recv_msg(sock: socket.socket, expected_magic: bytes) -> Tuple[str, bytes]:
    header = recv_exact(sock, 24)
    magic = header[:4]
    if magic != expected_magic:
        raise ValueError(f"Magic mismatch: {magic.hex()} != {expected_magic.hex()}")
    cmd = header[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
    length, checksum = struct.unpack("<I4s", header[16:24])
    if length > 4_000_000:
        raise ValueError(f"Oversized payload: {length}")
    payload = recv_exact(sock, length) if length else b""
    if dsha256(payload)[:4] != checksum:
        raise ValueError(f"Checksum mismatch on {cmd}")
    return cmd, payload


def parse_headers_payload(payload: bytes) -> List[Dict]:
    count, off = read_varint(payload, 0)
    out = []
    for _ in range(count):
        raw = payload[off : off + 80]
        if len(raw) < 80:
            break
        off += 80
        # Advance past tx_count varint (typically 0 in headers msg)
        tx_count, off = read_varint(payload, off)
        _ = tx_count

        version, prev_hash, merkle_root, ts, bits, nonce = struct.unpack("<i32s32sIII", raw)
        block_hash = dsha256(raw)[::-1].hex()
        out.append(
            {
                "hash": block_hash,
                "prev_hash": prev_hash[::-1].hex(),
                "merkle_root": merkle_root[::-1].hex(),
                "version": version,
                "timestamp_utc": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "bits": f"{bits:08x}",
                "nonce": nonce,
            }
        )
    return out


def load_existing_index(jsonl_path: Path) -> List[Dict]:
    if not jsonl_path.is_file():
        return []
    rows = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def fetch_for_chain(ticker: str, hosts: List[str], existing: List[Dict], timeout: float = 6.0) -> Tuple[List[Dict], Optional[str]]:
    cfg = CHAINS[ticker]
    by_hash = {r["hash"]: r for r in existing if "hash" in r}
    locator = [bytes.fromhex(existing[-1]["hash"])[::-1]] if existing else [b"\x00" * 32]

    for host in hosts:
        try:
            ip = socket.gethostbyname(host)
            with socket.create_connection((ip, cfg["port"]), timeout=timeout) as sock:
                sock.settimeout(timeout)
                sock.sendall(make_msg(cfg["magic"], "version", build_version_payload(cfg["protocol_version"], cfg["port"], ip, cfg["user_agent"])))

                peer_height = 0
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    cmd, payload = recv_msg(sock, cfg["magic"])
                    if cmd == "version" and len(payload) >= 84:
                        peer_height = struct.unpack_from("<i", payload, 80)[0]
                        sock.sendall(make_msg(cfg["magic"], "verack", b""))
                    elif cmd == "verack":
                        break

                sock.sendall(make_msg(cfg["magic"], "getheaders", build_getheaders_payload(cfg["protocol_version"], locator)))

                headers: List[Dict] = []
                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    cmd, payload = recv_msg(sock, cfg["magic"])
                    if cmd == "ping" and len(payload) >= 8:
                        sock.sendall(make_msg(cfg["magic"], "pong", payload[:8]))
                    elif cmd == "headers":
                        headers = parse_headers_payload(payload)
                        break

                now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                for h in headers:
                    h["source_endpoint"] = f"{host}:{cfg['port']}"
                    h["peer_height_hint"] = peer_height
                    h["seen_at_utc"] = now_iso
                    by_hash[h["hash"]] = h

                merged = list(by_hash.values())[-2000:]
                return merged, f"{host}:{cfg['port']}"
        except Exception:
            continue

    return existing[-2000:], None


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch P2P block headers into a rolling index")
    parser.add_argument("--out-dir", default="block-explorer/data")
    parser.add_argument("--hosts", default=",".join(DEFAULT_HOSTS))
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hosts = [h.strip() for h in args.hosts.split(",") if h.strip()]

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy": "Public P2P header sync only; zero wallet/dat access, zero IP retention.",
        "chains": {},
    }

    for ticker in ("BCC", "BCCX"):
        jsonl_path = out_dir / f"headers-{ticker.lower()}.jsonl"
        existing = load_existing_index(jsonl_path)
        updated, source = fetch_for_chain(ticker, hosts, existing)

        jsonl_path.write_text(
            "\n".join(json.dumps(r, separators=(",", ":")) for r in updated) + ("\n" if updated else ""),
            encoding="utf-8",
            newline="\n",
        )
        summary["chains"][ticker] = {
            "count": len(updated),
            "source_endpoint": source,
            "latest_hash": updated[-1]["hash"] if updated else None,
            "latest_timestamp_utc": updated[-1]["timestamp_utc"] if updated else None,
        }

    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
