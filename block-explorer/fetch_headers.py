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
        "user_agent": "/chainConnect-explorer:0.2/",
        "genesis": "00000d3bd95c47fa17c47e1e2732d7072a6c4014a2fa93873124418a8fd9a300",
    },
    "BCCX": {
        "magic": bytes.fromhex("b8087209"),
        "port": 33089,
        "protocol_version": 60013,
        "user_agent": "/chainConnect-explorer:0.2/",
        "genesis": "000003e4086c6030369ce90af75ec0b93e534f1072023d92090dcc4365522bb0",
    },
}

DEFAULT_HOSTS = ["chainconnect.network", "144.202.27.52"]

KEEP_ROWS = 2000
BATCH_LIMIT = 2000  # most headers one reply carries


def block_hash(raw: bytes) -> str:
    """Block hash of an 80-byte header. BCC and BCCX use Scrypt, not double SHA-256."""
    return hashlib.scrypt(raw, salt=raw, n=1024, r=1, p=1, dklen=32)[::-1].hex()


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


def parse_headers_payload(payload: bytes) -> List[bytes]:
    """Return the raw 80-byte headers of a "headers" message.

    These chains send each one as header + transaction count + block signature
    (both empty), so 82 bytes. Skipping only the count shifts every later read.
    """
    count, off = read_varint(payload, 0)
    out = []
    for _ in range(count):
        raw = payload[off : off + 80]
        if len(raw) < 80:
            raise ValueError("Truncated headers message")
        _, off = read_varint(payload, off + 80)
        sig_len, off = read_varint(payload, off)
        off += sig_len
        out.append(raw)
    if off != len(payload):
        raise ValueError("Unexpected headers layout")
    return out


def prev_of(raw: bytes) -> str:
    return raw[4:36][::-1].hex()


def make_row(raw: bytes, height: int, source: str, seen_at: str) -> Dict:
    version, prev_hash, merkle_root, ts, bits, nonce = struct.unpack("<i32s32sIII", raw)
    return {
        "height": height,
        "hash": block_hash(raw),
        "prev_hash": prev_hash[::-1].hex(),
        "merkle_root": merkle_root[::-1].hex(),
        "version": version,
        "timestamp_utc": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bits": f"{bits:08x}",
        "nonce": nonce,
        "source_endpoint": source,
        "seen_at_utc": seen_at,
    }


def row_is_valid(row: Dict) -> bool:
    """True if the row's hash really is the Scrypt hash of its own fields."""
    try:
        ts = datetime.strptime(row["timestamp_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        raw = struct.pack(
            "<i32s32sIII",
            row["version"],
            bytes.fromhex(row["prev_hash"])[::-1],
            bytes.fromhex(row["merkle_root"])[::-1],
            int(ts.timestamp()),
            int(row["bits"], 16),
            row["nonce"],
        )
        return int(row["height"]) > 0 and block_hash(raw) == row["hash"]
    except (KeyError, TypeError, ValueError, struct.error):
        return False


def load_existing_index(jsonl_path: Path) -> List[Dict]:
    """Load the saved index. Anything that does not verify and link is discarded whole."""
    if not jsonl_path.is_file():
        return []
    rows: List[Dict] = []
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            return []
        if not row_is_valid(row) or (rows and row["prev_hash"] != rows[-1]["hash"]):
            return []
        rows.append(row)
    return rows


def build_locator(rows: List[Dict], genesis: str) -> List[bytes]:
    """Newest first. Starts a few blocks back so a small reorg is picked up."""
    picks = [rows[-i]["hash"] for i in (10, 100, len(rows)) if 0 < i <= len(rows)] if rows else []
    return [bytes.fromhex(h)[::-1] for h in picks + [genesis]]


class HeaderWalk:
    """Extends the saved index one reply at a time, keeping only the newest rows."""

    def __init__(self, rows: List[Dict], genesis: str):
        self.genesis = genesis
        self.rows = rows          # verified rows
        self.pending: List[Tuple[bytes, int]] = []  # (raw, height) not yet hashed
        self.tip_hash = rows[-1]["hash"] if rows else genesis
        self.tip_height = rows[-1]["height"] if rows else 0

    def locator(self) -> List[bytes]:
        if self.pending:
            return [bytes.fromhex(self.tip_hash)[::-1]]
        return build_locator(self.rows, self.genesis)

    def add(self, batch: List[bytes]) -> None:
        parent = prev_of(batch[0])
        if parent != self.tip_hash:
            # The peer resumed from an earlier block: drop what came after it.
            if self.pending:
                raise ValueError("Reply does not follow the previous one")
            if parent == self.genesis:
                self.rows, self.tip_height = [], 0
            else:
                at = next((i for i, r in enumerate(self.rows) if r["hash"] == parent), None)
                if at is None:
                    raise ValueError("Reply does not connect to the saved index")
                self.rows = self.rows[: at + 1]
                self.tip_height = self.rows[-1]["height"]
        for raw in batch:
            self.tip_height += 1
            self.pending.append((raw, self.tip_height))
        if len(self.pending) > KEEP_ROWS:
            del self.pending[:-KEEP_ROWS]
            self.rows = []  # no longer next to the new headers, and too old to keep
        # Only the last header needs hashing now, to ask for the next reply.
        self.tip_hash = block_hash(batch[-1])

    def finish(self, source: str) -> List[Dict]:
        """Hash the new headers and check that every one links to the one before."""
        seen_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows = list(self.rows)
        for raw, height in self.pending:
            row = make_row(raw, height, source, seen_at)
            if rows and row["prev_hash"] != rows[-1]["hash"]:
                raise ValueError(f"Broken link at height {height}")
            rows.append(row)
        self.rows, self.pending = rows[-KEEP_ROWS:], []
        return self.rows


def peer_start_height(payload: bytes) -> int:
    if len(payload) < 81:
        return 0
    ua_len, pos = read_varint(payload, 80)
    if pos + ua_len + 4 > len(payload):
        return 0
    return struct.unpack_from("<i", payload, pos + ua_len)[0]


def progress(walk: "HeaderWalk", peer_height: int, began: float, began_at: int) -> str:
    stamp = struct.unpack_from("<I", walk.pending[-1][0], 68)[0]
    line = f"block {walk.tip_height:,} ({datetime.fromtimestamp(stamp, tz=timezone.utc):%Y-%m-%d})"
    done, elapsed = walk.tip_height - began_at, time.monotonic() - began
    if peer_height > walk.tip_height and done > 0 and elapsed > 2:
        minutes = (peer_height - walk.tip_height) * elapsed / done / 60
        line += f", {walk.tip_height * 100 // peer_height}%, about {minutes:.0f} min left"
    return line


def fetch_for_chain(
    ticker: str,
    hosts: List[str],
    existing: List[Dict],
    timeout: float = 20.0,
    max_seconds: float = 900.0,
) -> Tuple[List[Dict], Optional[str], Dict]:
    """Walk forward from the saved index to the peer's newest block.

    The first run starts at the beginning of the chain. If time runs out, the
    progress is saved and the next run carries on from there.
    """
    cfg = CHAINS[ticker]
    stop_at = time.monotonic() + max_seconds
    rows, source_used = existing, None
    state = {"synced": False, "peer_height": 0, "interrupted": False}

    for host in hosts:
        walk = HeaderWalk(rows, cfg["genesis"])
        source = f"{host}:{cfg['port']}"
        try:
            ip = socket.gethostbyname(host)
            with socket.create_connection((ip, cfg["port"]), timeout=timeout) as sock:
                sock.settimeout(timeout)
                sock.sendall(make_msg(cfg["magic"], "version", build_version_payload(cfg["protocol_version"], cfg["port"], ip, cfg["user_agent"])))

                deadline = time.monotonic() + timeout
                while time.monotonic() < deadline:
                    cmd, payload = recv_msg(sock, cfg["magic"])
                    if cmd == "version":
                        state["peer_height"] = peer_start_height(payload)
                        sock.sendall(make_msg(cfg["magic"], "verack", b""))
                    elif cmd == "verack":
                        break

                replies = 0
                began, began_at = time.monotonic(), walk.tip_height
                print(f"[{ticker}] connected to {host}, peer is at block {state['peer_height']:,}. Ctrl+C saves and stops.", flush=True)
                while True:
                    sock.sendall(make_msg(cfg["magic"], "getheaders", build_getheaders_payload(cfg["protocol_version"], walk.locator())))
                    deadline = time.monotonic() + timeout
                    while True:
                        if time.monotonic() > deadline:
                            raise TimeoutError("No headers reply")
                        cmd, payload = recv_msg(sock, cfg["magic"])
                        if cmd == "ping" and len(payload) >= 8:
                            sock.sendall(make_msg(cfg["magic"], "pong", payload[:8]))
                        elif cmd == "headers":
                            break
                    batch = parse_headers_payload(payload)
                    if batch:
                        walk.add(batch)
                        replies += 1
                        if replies % 10 == 1:
                            print(f"[{ticker}] {progress(walk, state['peer_height'], began, began_at)}", flush=True)
                    if len(batch) < BATCH_LIMIT:
                        state["synced"] = True
                        break
                    if time.monotonic() > stop_at:
                        break
        except KeyboardInterrupt:
            state["interrupted"] = True
            print(f"\n[{ticker}] stopping, saving what has arrived...", flush=True)
        except Exception as exc:
            print(f"[{ticker}] {host}: {type(exc).__name__}: {exc}")
        # Keep whatever arrived, but only if it all links up.
        if walk.pending:
            try:
                rows, source_used = walk.finish(source), source
            except ValueError as exc:
                print(f"[{ticker}] {host}: rejected: {exc}")
                state["synced"] = False
        elif state["synced"]:
            source_used = source
        if state["synced"] or state["interrupted"] or time.monotonic() > stop_at:
            break

    return rows, source_used, state


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch P2P block headers into a rolling index")
    parser.add_argument("--out-dir", default="block-explorer/data")
    parser.add_argument("--hosts", default=",".join(DEFAULT_HOSTS))
    parser.add_argument("--max-seconds", type=float, default=900.0, help="time limit per chain")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    hosts = [h.strip() for h in args.hosts.split(",") if h.strip()]

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy": "Public P2P header sync only; zero wallet/dat access, zero IP retention.",
        "chains": {},
    }

    interrupted = False
    for ticker in ("BCC", "BCCX"):
        jsonl_path = out_dir / f"headers-{ticker.lower()}.jsonl"
        existing = load_existing_index(jsonl_path)
        if interrupted:
            updated, source, state = existing, None, {"synced": False, "peer_height": 0}
        else:
            updated, source, state = fetch_for_chain(ticker, hosts, existing, max_seconds=args.max_seconds)
            interrupted = state["interrupted"]

        jsonl_path.write_text(
            "\n".join(json.dumps(r, separators=(",", ":")) for r in updated) + ("\n" if updated else ""),
            encoding="utf-8",
            newline="\n",
        )
        summary["chains"][ticker] = {
            "count": len(updated),
            "source_endpoint": source,
            "synced": state["synced"],
            "peer_height": state["peer_height"],
            "tip_height": updated[-1]["height"] if updated else None,
            "latest_hash": updated[-1]["hash"] if updated else None,
            "latest_timestamp_utc": updated[-1]["timestamp_utc"] if updated else None,
        }

    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
