#!/usr/bin/env python3
"""
BlockPress v1.2 - Zero-Server Dual-Chain Static Snapshot Publisher
Targets: BitconnectCoin (BCC) & BitconnectX (BCCX)
Reads local blk0001.dat files strictly in read-only ("rb") mode.
Zero RPC, zero wallet.dat access, zero network sockets.
"""

import argparse
import hashlib
import json
import os
import statistics
import struct
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional

CHAINS = {
    "BCC": {
        "name": "BitconnectCoin",
        "port": 9239,
        "magic": bytes.fromhex("325e6f86"),
    },
    "BCCX": {
        "name": "BitconnectX",
        "port": 33089,
        "magic": bytes.fromhex("b8087209"),
    },
}

DEFAULT_TAIL_BYTES = 16 * 1024 * 1024
DEFAULT_MAX_BLOCKS = 120


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def block_hash_hex(header: bytes) -> str:
    """Block hash of an 80-byte header. BCC and BCCX use Scrypt, not double SHA-256."""
    return hashlib.scrypt(header, salt=header, n=1024, r=1, p=1, dklen=32)[::-1].hex()


def mark_orphans(blocks: List[Dict]) -> None:
    """Flag blocks that are not on the longest chain found among these blocks."""
    parent = {b["hash"]: b["prev_hash"] for b in blocks}

    def path(tip: str) -> List[str]:
        out = []
        while tip in parent:
            out.append(tip)
            tip = parent[tip]
        return out

    main_chain = set(max((path(h) for h in parent), key=len, default=[]))
    for block in blocks:
        block["orphan"] = block["hash"] not in main_chain


def compute_telemetry(blocks: List[Dict], now_ts: int) -> Dict:
    if not blocks:
        return {
            "median_size_bytes": 0,
            "max_size_bytes": 0,
            "anomaly_threshold_bytes": 2048,
            "anomaly_count": 0,
            "version_breakdown": {},
            "bits_breakdown": {},
            "min_timestamp": None,
            "max_timestamp": None,
            "clock_drift_sec": None,
        }

    sizes = [b["size_bytes"] for b in blocks]
    med_size = int(statistics.median(sizes))
    anomaly_threshold = max(2048, med_size * 4)

    for b in blocks:
        b["size_anomaly"] = b["size_bytes"] >= anomaly_threshold

    versions = Counter(str(b["version"]) for b in blocks)
    bits_dist = Counter(b["bits"] for b in blocks)
    timestamps = [b["timestamp"] for b in blocks if b["timestamp"] > 0]
    max_ts = max(timestamps) if timestamps else None

    return {
        "median_size_bytes": med_size,
        "max_size_bytes": max(sizes),
        "anomaly_threshold_bytes": anomaly_threshold,
        "anomaly_count": sum(1 for b in blocks if b["size_anomaly"]),
        "version_breakdown": dict(versions.most_common(5)),
        "bits_breakdown": dict(bits_dist.most_common(5)),
        "min_timestamp": min(timestamps) if timestamps else None,
        "max_timestamp": max_ts,
        "clock_drift_sec": (max_ts - now_ts) if max_ts is not None else None,
    }


def scan_blk_tail(
    path: Optional[str],
    magic: bytes,
    now_ts: int,
    tail_bytes: int = DEFAULT_TAIL_BYTES,
    max_blocks: int = DEFAULT_MAX_BLOCKS,
) -> Dict:
    if not path or not os.path.isfile(path):
        return {
            "available": False,
            "file": os.path.basename(path) if path else None,
            "blocks": [],
            "telemetry": compute_telemetry([], now_ts),
        }

    file_size = os.path.getsize(path)
    start_offset = max(0, file_size - tail_bytes)

    with open(path, "rb") as f:
        f.seek(start_offset)
        buf = f.read()

    blocks: List[Dict] = []
    pos = 0
    buf_len = len(buf)

    while pos + 8 <= buf_len:
        idx = buf.find(magic, pos)
        if idx == -1 or idx + 8 > buf_len:
            break

        block_size = struct.unpack_from("<I", buf, idx + 4)[0]
        header_start = idx + 8
        block_end = header_start + block_size

        if 80 <= block_size <= 4_000_000 and block_end <= buf_len:
            header = buf[header_start : header_start + 80]
            version, prev_hash, merkle_root, ts, bits, nonce = struct.unpack(
                "<I32s32sIII", header
            )
            blocks.append(
                {
                    "offset": start_offset + idx,
                    "size_bytes": block_size,
                    "header": header,
                    "prev_hash": prev_hash[::-1].hex(),
                    "merkle_root": merkle_root[::-1].hex(),
                    "version": version,
                    "timestamp": ts,
                    "bits": f"0x{bits:08x}",
                    "nonce": nonce,
                }
            )
            pos = block_end
        else:
            pos = idx + 1

    telemetry = compute_telemetry(blocks, now_ts)
    # Scrypt is slow, so only the newest blocks are hashed (plus a margin to find the tip).
    newest = blocks[-(max_blocks + 50):]
    for block in newest:
        block["hash"] = block_hash_hex(block.pop("header"))
    mark_orphans(newest)
    recent = newest[-max_blocks:][::-1]

    return {
        "available": True,
        "file": os.path.basename(path),
        "file_size_bytes": file_size,
        "scanned_from_offset": start_offset,
        "blocks_found_in_tail": len(blocks),
        "telemetry": telemetry,
        "blocks": recent,
    }


def render_html(snapshot: Dict) -> str:
    data_json = json.dumps(snapshot).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>BlockPress v1.2 — chainConnect.network Dual-Chain Explorer</title>
<style>
  :root, [data-theme="dark"] {{
    --bg: #000000; --card: #121212; --text: #eeeeee; --muted: #b0b0b0;
    --accent: #ffa938; --border: #3a3a3a; --warn: #d29922; --row-hover: #1c1c1c;
  }}
  [data-theme="light"] {{
    --bg: #eef1f5; --card: #ffffff; --text: #161b22; --muted: #57606a;
    --accent: #b45309; --border: #d0d7de; --warn: #9a6700; --row-hover: #f6f8fa;
  }}
  body {{ margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; background: var(--bg); color: var(--text); padding: 24px; }}
  .topbar {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 14px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  input, button {{ font: inherit; font-size: 12px; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--card); color: var(--text); }}
  button {{ cursor: pointer; }}
  .meta {{ color: var(--muted); font-size: 12px; margin-bottom: 14px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 460px), 1fr)); gap: 16px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 12px 0; }}
  .kpi {{ border: 1px solid var(--border); border-radius: 6px; padding: 8px; font-size: 11px; }}
  .kpi strong {{ display: block; font-size: 14px; margin-top: 2px; }}
  .badge {{ font-size: 10px; padding: 2px 6px; border-radius: 999px; border: 1px solid var(--border); }}
  .warn {{ color: var(--warn); border-color: var(--warn); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11px; margin-top: 10px; }}
  th, td {{ text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  tr.block-row {{ cursor: pointer; }}
  tr.block-row:hover {{ background: var(--row-hover); }}
  .hash {{ color: var(--accent); word-break: break-all; }}
  .detail {{ font-size: 11px; background: var(--row-hover); padding: 8px; border-radius: 6px; margin-top: 6px; display: none; }}
  .overlay-box {{ margin-bottom: 16px; border: 1px dashed var(--border); border-radius: 8px; padding: 12px; font-size: 12px; }}
  svg {{ width: 100%; height: 56px; display: block; margin-top: 8px; }}
  @media (max-width:600px) {{ table {{ display:block; overflow-x:auto; }} h1 {{ overflow-wrap:anywhere; }} }}
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <h1 style="margin:0;">BlockPress v1.2 — BCC &amp; BCCX</h1>
      <div class="meta" id="meta" style="margin:4px 0 0;"></div>
    </div>
    <div class="controls">
      <input id="search" type="search" placeholder="Filter hash / offset / bits..." />
      <label style="font-size:12px;"><input id="onlyAnomalies" type="checkbox" /> Anomalies only</label>
      <button id="exportJson" type="button">Download JSON</button>
      <button id="toggleOverlay" type="button">Mesh Overlay</button>
      <button id="toggleTheme" type="button">Dark / Light</button>
    </div>
  </div>
  <div id="overlay" class="overlay-box" style="display:none;"></div>
  <div class="grid" id="chains"></div>
<script>
const SNAPSHOT = {data_json};
const PEERS_URL = "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/p2p-seed/peers.json";
const HEALTH_URL = "https://raw.githubusercontent.com/ThebCC/chainConnect.network/master/network-status/health.json";

document.getElementById("meta").textContent =
  `${{SNAPSHOT.generated_at_utc}} • ${{SNAPSHOT.privacy_policy}}`;

document.getElementById("toggleTheme").addEventListener("click", () => {{
  const cur = document.documentElement.getAttribute("data-theme");
  document.documentElement.setAttribute("data-theme", cur === "light" ? "dark" : "light");
}});

document.getElementById("exportJson").addEventListener("click", () => {{
  const blob = new Blob([JSON.stringify(SNAPSHOT, null, 2)], {{ type: "application/json" }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "snapshot.json";
  a.click();
  URL.revokeObjectURL(url);
}});

document.getElementById("toggleOverlay").addEventListener("click", async () => {{
  const box = document.getElementById("overlay");
  box.style.display = "block";
  box.textContent = "Fetching static peers.json & health.json...";
  try {{
    const [pRes, hRes] = await Promise.all([fetch(PEERS_URL), fetch(HEALTH_URL)]);
    const peers = pRes.ok ? await pRes.json() : null;
    const health = hRes.ok ? await hRes.json() : null;
    const bccP = peers?.chains?.BCC;
    const bccxP = peers?.chains?.BCCX;
    box.innerHTML =
      `<strong>Opt-In Mesh Overlay</strong> — ` +
      `BCC: ${{bccP ? `${{bccP.reachable_count}}/${{bccP.probed_count}} (tip ${{bccP.consensus_height}})` : "n/a"}} • ` +
      `BCCX: ${{bccxP ? `${{bccxP.reachable_count}}/${{bccxP.probed_count}} (tip ${{bccxP.consensus_height}})` : "n/a"}}` +
      (health?.generated_at_utc ? ` • Health: ${{health.generated_at_utc}}` : "");
  }} catch (e) {{
    box.textContent = `Overlay unavailable (${{e.message}}). Offline snapshot intact.`;
  }}
}});

function sparklineSvg(blocks) {{
  if (!blocks || blocks.length < 2) return "";
  const ordered = blocks.slice(0, 60).reverse();
  const sizes = ordered.map(b => b.size_bytes);
  const maxS = Math.max(...sizes, 1);
  const sizePts = sizes.map((v, i) => {{
    const x = (i / (sizes.length - 1)) * 400;
    const y = 50 - (Math.log10(v + 1) / Math.log10(maxS + 1)) * 44;
    return `${{x.toFixed(1)}},${{y.toFixed(1)}}`;
  }}).join(" ");
  return `<svg viewBox="0 0 400 56" aria-label="Log block size sparkline"><polyline fill="none" stroke="currentColor" stroke-width="2" points="${{sizePts}}" /></svg>`;
}}

function fmtDrift(sec) {{
  if (sec == null) return "n/a";
  const sign = sec >= 0 ? "+" : "-";
  const abs = Math.abs(sec);
  if (abs < 60) return `${{sign}}${{abs}}s vs UTC`;
  if (abs < 3600) return `${{sign}}${{Math.round(abs / 60)}}m vs UTC`;
    const hrs = (abs / 3600).toFixed(1).replace(/\\.0$/, "");
  return `${{sign}}${{hrs}}h vs UTC`;
}}

function render() {{
  const q = document.getElementById("search").value.trim().toLowerCase();
  const onlyAnom = document.getElementById("onlyAnomalies").checked;
  const root = document.getElementById("chains");
  root.innerHTML = "";

  for (const [ticker, info] of Object.entries(SNAPSHOT.chains)) {{
    const card = document.createElement("div");
    card.className = "card";
    if (!info.available) {{
      card.innerHTML = `<h2>${{ticker}} <span class="badge warn">missing</span></h2><p class="meta">No blk0001.dat provided.</p>`;
      root.appendChild(card);
      continue;
    }}
    const t = info.telemetry || {{}};
    const filtered = (info.blocks || []).filter(b => {{
      if (onlyAnom && !b.size_anomaly) return false;
      if (!q) return true;
      return String(b.offset).includes(q) || b.hash.toLowerCase().includes(q) || b.bits.toLowerCase().includes(q);
    }});

    const rows = filtered.map((b, idx) => {{
      const anom = b.orphan ? `<span class="badge warn">orphan</span>` : b.size_anomaly ? `<span class="badge warn">anomaly</span>` : `<span class="badge">normal</span>`;
      const verifyCmd = `python -c "import hashlib; f=open('blk0001.dat','rb'); f.seek(${{b.offset}}+8); h=f.read(80); print(hashlib.scrypt(h,salt=h,n=1024,r=1,p=1,dklen=32)[::-1].hex())"`;
      return `
        <tr class="block-row" onclick="const d=document.getElementById('d-${{ticker}}-${{idx}}'); d.style.display=d.style.display==='block'?'none':'block';">
          <td>${{b.offset}}</td>
          <td>${{anom}}</td>
          <td class="hash">${{b.hash.slice(0, 14)}}…</td>
          <td>${{new Date(b.timestamp * 1000).toISOString().slice(0, 19).replace("T", " ")}}</td>
          <td>${{b.size_bytes}} B</td>
        </tr>
        <tr><td colspan="5" style="padding:0;border:0;">
          <div class="detail" id="d-${{ticker}}-${{idx}}">
            <div><strong>Hash:</strong> <span class="hash">${{b.hash}}</span></div>
            <div><strong>Prev:</strong> ${{b.prev_hash}}</div>
            <div><strong>Merkle:</strong> ${{b.merkle_root}}</div>
            <div><strong>Ver / Bits / Nonce:</strong> ${{b.version}} / ${{b.bits}} / ${{b.nonce}}</div>
            <div style="margin-top:4px;"><strong>Verify:</strong> <code>${{verifyCmd}}</code></div>
          </div>
        </td></tr>`;
    }}).join("");

    card.innerHTML = `
      <h2>${{ticker}} — ${{info.name}} <span class="badge">magic ${{info.magic}} • :${{info.port}}</span></h2>
      <div class="meta">${{info.file}} (${{info.file_size_bytes.toLocaleString()}} B) • tail from ${{info.scanned_from_offset.toLocaleString()}} • ${{fmtDrift(t.clock_drift_sec)}}</div>
      <div class="kpis">
        <div class="kpi">Tail Blocks<strong>${{info.blocks_found_in_tail.toLocaleString()}}</strong></div>
        <div class="kpi">Median Size<strong>${{t.median_size_bytes}} B</strong></div>
        <div class="kpi">Max Size<strong>${{t.max_size_bytes.toLocaleString()}} B</strong></div>
        <div class="kpi">Anomalies<strong>${{t.anomaly_count ?? 0}}</strong></div>
      </div>
      ${{sparklineSvg(info.blocks)}}
      <table>
        <thead><tr><th>Offset</th><th>Class</th><th>Hash</th><th>UTC</th><th>Size</th></tr></thead>
        <tbody>${{rows || '<tr><td colspan="5" class="meta">No matching blocks.</td></tr>'}}</tbody>
      </table>`;
    root.appendChild(card);
  }}
}}

document.getElementById("search").addEventListener("input", render);
document.getElementById("onlyAnomalies").addEventListener("change", render);
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="BlockPress v1.2 dual-chain static publisher")
    parser.add_argument("--bcc-blk", default=None, help="Path to BCC blk0001.dat")
    parser.add_argument("--bccx-blk", default=None, help="Path to BCCX blk0001.dat")
    parser.add_argument("--out", default="dist", help="Output directory")
    parser.add_argument("--tail-mb", type=int, default=16, help="Tail MB to scan")
    parser.add_argument("--max-blocks", type=int, default=DEFAULT_MAX_BLOCKS, help="Blocks per chain in bundle")
    args = parser.parse_args()

    now_ts = int(datetime.now(timezone.utc).timestamp())
    tail_bytes = args.tail_mb * 1024 * 1024
    chains_out = {}
    for ticker, cfg in CHAINS.items():
        blk_path = args.bcc_blk if ticker == "BCC" else args.bccx_blk
        res = scan_blk_tail(blk_path, cfg["magic"], now_ts=now_ts, tail_bytes=tail_bytes, max_blocks=args.max_blocks)
        res["name"] = cfg["name"]
        res["magic"] = cfg["magic"].hex()
        res["port"] = cfg["port"]
        chains_out[ticker] = res

    snapshot = {
        "service": "chainConnect.network/BlockPress",
        "version": "1.2.0",
        "privacy_policy": "Read-only blk0001.dat tail scan. Zero RPC, zero wallet.dat access, zero IP retention.",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "chains": chains_out,
    }

    os.makedirs(args.out, exist_ok=True)
    snap_path = os.path.join(args.out, "snapshot.json")
    html_path = os.path.join(args.out, "index.html")
    sha_path = os.path.join(args.out, "snapshot.sha256")

    with open(snap_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(snapshot, f, indent=2)
        f.write("\n")

    with open(html_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(render_html(snapshot))

    hashes = [
        f"{sha256_file(snap_path)}  snapshot.json",
        f"{sha256_file(html_path)}  index.html",
    ]
    with open(sha_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(hashes) + "\n")

    print(f"BlockPress v1.2 written to {args.out}/ (snapshot.json, index.html, snapshot.sha256)")


if __name__ == "__main__":
    main()
