#!/usr/bin/env python3
"""Zero-dependency dual-chain anchor receipt & combined entropy helper."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_dual_anchor(
    ts_utc: str,
    bcc_tip_hex: str | None,
    bcc_height: int | None,
    bccx_tip_hex: str | None,
    bccx_height: int | None,
    max_age_blocks: int = 50,
) -> dict[str, Any]:
    has_bcc = bool(bcc_tip_hex and bcc_height is not None)
    has_bccx = bool(bccx_tip_hex and bccx_height is not None)

    if has_bcc and has_bccx:
        material = (
            b"thebcc:dual-anchor:v1:"
            + str(bcc_tip_hex).strip().lower().encode("ascii")
            + b":"
            + str(bccx_tip_hex).strip().lower().encode("ascii")
        )
        mode = "dual_anchored"
        degraded = False
    elif has_bcc:
        material = b"thebcc:single-anchor:bcc:v1:" + str(bcc_tip_hex).strip().lower().encode("ascii")
        mode = "degraded_single_chain"
        degraded = True
    elif has_bccx:
        material = b"thebcc:single-anchor:bccx:v1:" + str(bccx_tip_hex).strip().lower().encode("ascii")
        mode = "degraded_single_chain"
        degraded = True
    else:
        material = b"thebcc:anchor:unavailable:v1"
        mode = "unavailable"
        degraded = True

    return {
        "schema_version": 1,
        "ts_utc": ts_utc,
        "mode": mode,
        "degraded_single_chain": degraded,
        "max_age_blocks": max_age_blocks,
        "bcc": {"height": bcc_height, "tip": bcc_tip_hex},
        "bccx": {"height": bccx_height, "tip": bccx_tip_hex},
        "anchor_sha256": hashlib.sha256(material).hexdigest(),
    }


if __name__ == "__main__":
    sample = compute_dual_anchor(
        "2026-12-28T00:00:00Z",
        "00" * 32,
        2429324,
        None,
        None,
    )
    print(json.dumps(sample, indent=2))
