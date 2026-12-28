#!/usr/bin/env python3
"""Compute dual-chain anchor digest & runner capability metadata (watch-only)."""

import hashlib
import os
import socket
from typing import Any, Dict


def detect_runner_capability() -> Dict[str, bool]:
    has_ipv6 = False
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as s:
            s.connect(("2606:4700:4700::1111", 53))
            has_ipv6 = True
    except OSError:
        has_ipv6 = False

    return {
        "ipv4_egress": True,
        "has_ipv6": has_ipv6,
        "tor_socks_available": bool(os.environ.get("TOR_SOCKS_ADDR")),
    }


def compute_dual_anchor(
    ts_utc: str,
    bcc_tip_hex: str | None,
    bcc_height: int | None,
    bccx_tip_hex: str | None,
    bccx_height: int | None,
) -> Dict[str, Any]:
    bcc_bytes = bytes.fromhex(bcc_tip_hex.strip()) if bcc_tip_hex else b""
    bccx_bytes = bytes.fromhex(bccx_tip_hex.strip()) if bccx_tip_hex else b""
    bcc_ok = bool(bcc_bytes and (bcc_height or 0) > 0)
    bccx_ok = bool(bccx_bytes and (bccx_height or 0) > 0)

    if bcc_ok and bccx_ok:
        mode = "dual_anchored"
        degraded_single_chain = False
    elif bcc_ok or bccx_ok:
        mode = "degraded_single_chain"
        degraded_single_chain = True
    else:
        mode = "unavailable"
        degraded_single_chain = True

    digest = hashlib.sha256(b"thebcc:dual-anchor:v1:" + bcc_bytes + bccx_bytes).hexdigest()
    return {
        "timestamp_utc": ts_utc,
        "mode": mode,
        "degraded_single_chain": degraded_single_chain,
        "anchor_sha256": digest,
        "bcc_included": bcc_ok,
        "bccx_included": bccx_ok,
    }
