from __future__ import annotations

import hashlib
import json
import socket
import struct
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

CHAINS: dict[str, dict[str, Any]] = {
    "BCC": {
        "name": "BitConnect",
        "repo": "https://github.com/bitconnectCoin/bitconnectCoin",
        "port": 9239,
        "magic": "325e6f86",
        "protocol_version": 60013,
        "conf_name": "bitconnect.conf",
        "default_relays": ["chainconnect.network:9239"],
        "default_fallbacks": ["144.202.27.52:9239"],
    },
    "BCCX": {
        "name": "BitConnectX",
        "repo": "https://github.com/bitconnectCoin/bitconnectX",
        "port": 33089,
        "magic": "b8087209",
        "protocol_version": 60013,
        "conf_name": "bitconnectx.conf",
        "default_relays": ["chainconnect.network:33089"],
        "default_fallbacks": ["144.202.27.52:33089"],
    },
}


def _sha256d(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def _encode_varstr(value: str) -> bytes:
    raw = value.encode("utf-8")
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


def _build_msg(magic_hex: str, command: str, payload: bytes) -> bytes:
    magic = bytes.fromhex(magic_hex)
    checksum = _sha256d(payload)[:4]
    cmd = command.encode("ascii").ljust(12, b"\x00")
    return magic + cmd + struct.pack("<I", len(payload)) + checksum + payload


def _recv_exact(sock: socket.socket, count: int) -> bytes:
    buf = bytearray()
    while len(buf) < count:
        chunk = sock.recv(count - len(buf))
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def parse_host_port(entry: str, default_port: int) -> tuple[str, int]:
    item = entry.strip()
    if item.startswith("[") and "]:" in item:
        host, port_s = item[1:].split("]:", 1)
        return host, int(port_s)
    if item.count(":") == 1:
        host, port_s = item.split(":", 1)
        return host, int(port_s)
    return item, default_port


@dataclass
class EndpointProbe:
    endpoint: str
    family: str
    tcp_ok: bool
    latency_ms: float | None
    magic_ok: bool
    checksum_ok: bool
    version: int | None
    agent: str | None
    height: int | None
    clock_skew_sec: int | None
    gossip_addrs: int
    error: str | None = None


@dataclass
class SeedManifest:
    chain: str
    port: int
    magic: str
    generated_at_utc: str
    primary_relay: str
    verified_endpoints: list[str]
    fallback_endpoints: list[str]
    best_height: int | None


class ChainConnectClient:
    def __init__(
        self,
        connect_timeout: float = 6.0,
        io_timeout: float = 5.0,
        user_agent: str = "/chainConnect-SDK:0.1/",
    ) -> None:
        self.connect_timeout = connect_timeout
        self.io_timeout = io_timeout
        self.user_agent = user_agent

    def load_candidates(self, chain: str, seed_file: str | Path | None = None) -> tuple[list[str], list[str]]:
        key = chain.upper()
        if key not in CHAINS:
            raise ValueError(f"Unsupported chain: {chain}")
        cfg = CHAINS[key]
        relays = list(cfg["default_relays"])
        fallbacks = list(cfg["default_fallbacks"])

        if seed_file is not None:
            data = json.loads(Path(seed_file).read_text(encoding="utf-8"))
            if isinstance(data, dict):
                if isinstance(data.get("relays"), list):
                    relays = [str(x) for x in data["relays"]]
                if isinstance(data.get("fallbacks"), list):
                    fallbacks = [str(x) for x in data["fallbacks"]]
                chains_obj = data.get("chains")
                if isinstance(chains_obj, dict) and isinstance(chains_obj.get(key), dict):
                    c_entry = chains_obj[key]
                    if isinstance(c_entry.get("relays"), list):
                        relays = [str(x) for x in c_entry["relays"]]
                    if isinstance(c_entry.get("fallbacks"), list):
                        fallbacks = [str(x) for x in c_entry["fallbacks"]]
        return relays, fallbacks

    def probe_endpoint(self, host: str, port: int, magic_hex: str, proto_ver: int) -> EndpointProbe:
        endpoint = f"{host}:{port}"
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            return EndpointProbe(endpoint, "unresolved", False, None, False, False, None, None, None, None, 0, str(exc))

        last_err: str | None = None
        for family, _, _, _, sockaddr in infos:
            ip = sockaddr[0]
            fam_label = "IPv6" if family == socket.AF_INET6 else "IPv4"
            t0 = time.perf_counter()
            try:
                with socket.socket(family, socket.SOCK_STREAM) as sock:
                    sock.settimeout(self.connect_timeout)
                    sock.connect(sockaddr)
                    latency_ms = round((time.perf_counter() - t0) * 1000, 1)

                    now = int(time.time())
                    services = 1
                    if family == socket.AF_INET6:
                        ip_bytes = socket.inet_pton(socket.AF_INET6, ip)
                    else:
                        ip_bytes = b"\x00" * 10 + b"\xff\xff" + socket.inet_aton(ip)

                    payload = (
                        struct.pack("<iQq", proto_ver, services, now)
                        + struct.pack("<Q", services) + ip_bytes + struct.pack(">H", port)
                        + struct.pack("<Q", services) + b"\x00" * 16 + struct.pack(">H", 0)
                        + struct.pack("<Q", int(time.monotonic_ns()) & 0xFFFFFFFFFFFFFFFF)
                        + _encode_varstr(self.user_agent)
                        + struct.pack("<i", 0)
                        + b"\x01"
                    )
                    sock.settimeout(self.io_timeout)
                    sock.sendall(_build_msg(magic_hex, "version", payload))

                    hdr = _recv_exact(sock, 24)
                    if len(hdr) < 24:
                        return EndpointProbe(endpoint, fam_label, True, latency_ms, False, False, None, None, None, None, 0, "short_header")

                    rx_magic = hdr[:4].hex()
                    cmd = hdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
                    length = struct.unpack("<I", hdr[16:20])[0]
                    rx_csum = hdr[20:24]
                    body = _recv_exact(sock, min(length, 131072))
                    csum_ok = (len(body) == length and _sha256d(body)[:4] == rx_csum)
                    magic_ok = (rx_magic.lower() == magic_hex.lower())

                    version = agent = height = skew = None
                    if cmd == "version" and len(body) >= 85:
                        version = struct.unpack("<i", body[0:4])[0]
                        peer_ts = struct.unpack("<q", body[12:20])[0]
                        skew = int(peer_ts - now)
                        ua_len, ua_off = _read_compact_size(body, 80)
                        if ua_len is not None and len(body) >= ua_off + ua_len + 4:
                            agent = body[ua_off : ua_off + ua_len].decode("utf-8", errors="replace")
                            height = struct.unpack("<i", body[ua_off + ua_len : ua_off + ua_len + 4])[0]

                        sock.sendall(_build_msg(magic_hex, "verack", b""))
                        sock.sendall(_build_msg(magic_hex, "getaddr", b""))

                    gossip_addrs = 0
                    try:
                        ghdr = _recv_exact(sock, 24)
                        if len(ghdr) == 24:
                            gcmd = ghdr[4:16].rstrip(b"\x00").decode("ascii", errors="replace")
                            glen = struct.unpack("<I", ghdr[16:20])[0]
                            gbody = _recv_exact(sock, min(glen, 262144))
                            if gcmd == "addr" and gbody:
                                cnt, _ = _read_compact_size(gbody, 0)
                                gossip_addrs = int(cnt or 0)
                    except OSError:
                        pass

                    return EndpointProbe(
                        endpoint=endpoint,
                        family=fam_label,
                        tcp_ok=True,
                        latency_ms=latency_ms,
                        magic_ok=magic_ok,
                        checksum_ok=csum_ok,
                        version=version,
                        agent=agent,
                        height=height,
                        clock_skew_sec=skew,
                        gossip_addrs=gossip_addrs,
                    )
            except OSError as exc:
                last_err = str(exc)

        return EndpointProbe(endpoint, "IPv4/IPv6", False, None, False, False, None, None, None, None, 0, last_err)

    def probe_chain(self, chain: str, seed_file: str | Path | None = None) -> dict[str, Any]:
        key = chain.upper()
        cfg = CHAINS[key]
        relays, fallbacks = self.load_candidates(key, seed_file)

        probes: list[EndpointProbe] = []
        for entry in relays + fallbacks:
            host, port = parse_host_port(entry, cfg["port"])
            probes.append(self.probe_endpoint(host, port, cfg["magic"], cfg["protocol_version"]))

        healthy = [p for p in probes if p.tcp_ok and p.magic_ok]
        healthy.sort(key=lambda p: p.latency_ms if p.latency_ms is not None else 999999.0)
        heights = [p.height for p in healthy if isinstance(p.height, int)]
        best_height = max(heights) if heights else None

        return {
            "chain": key,
            "repo": cfg["repo"],
            "port": cfg["port"],
            "magic": cfg["magic"],
            "checked_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "best_height": best_height,
            "verified_endpoints": [p.endpoint for p in healthy],
            "probes": [asdict(p) for p in probes],
        }

    def render_conf(self, chain: str, report: dict[str, Any], include_fallbacks: bool = True) -> str:
        key = chain.upper()
        cfg = CHAINS[key]
        relays, fallbacks = self.load_candidates(key)
        lines = [
            f"# {cfg['name']} ({cfg['conf_name']}) - generated {report.get('checked_at_utc', '')}",
            f"# port={cfg['port']} magic={cfg['magic']} upstream={cfg['repo']}",
            "server=0",
            "listen=1",
        ]
        seen: set[str] = set()
        for ep in report.get("verified_endpoints") or relays:
            if ep not in seen:
                seen.add(ep)
                lines.append(f"addnode={ep}")
        if include_fallbacks:
            for ep in fallbacks:
                if ep not in seen:
                    seen.add(ep)
                    lines.append(f"# fallback")
                    lines.append(f"addnode={ep}")
        return "\n".join(lines) + "\n"

    def build_manifest(self, chain: str, report: dict[str, Any]) -> dict[str, Any]:
        key = chain.upper()
        cfg = CHAINS[key]
        relays, fallbacks = self.load_candidates(key)
        manifest = SeedManifest(
            chain=key,
            port=cfg["port"],
            magic=cfg["magic"],
            generated_at_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            primary_relay=relays[0] if relays else f"chainconnect.network:{cfg['port']}",
            verified_endpoints=list(report.get("verified_endpoints") or []),
            fallback_endpoints=fallbacks,
            best_height=report.get("best_height"),
        )
        return asdict(manifest)
