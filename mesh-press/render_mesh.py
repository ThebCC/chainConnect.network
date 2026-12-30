#!/usr/bin/env python3
"""
MeshPress v1.0 - Zero-Server Live Telemetry Publisher for chainConnect.network
Reads public JSON telemetry (peers.json, health.json, connections.json) only.
Zero blk0001.dat access, zero wallet.dat access, zero RPC, zero network sockets.
"""

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def render_html(bundle: Dict[str, Any]) -> str:
    data_json = json.dumps(bundle).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>MeshPress — chainConnect.network Live Mesh</title>
<style>
  :root {{
    --bg: #eef1f5; --card: #ffffff; --text: #161b22; --muted: #57606a;
    --accent: #f38b1c; --accent-x: #14b8a6; --border: #d0d7de;
    --ok: #1a7f37; --warn: #9a6700; --row-hover: #f6f8fa;
  }}
  [data-theme="dark"] {{
    --bg: #000000; --card: #121212; --text: #eeeeee; --muted: #b0b0b0;
    --accent: #ffa938; --accent-x: #2dd4bf; --border: #3a3a3a;
    --ok: #3fb950; --warn: #d29922; --row-hover: #1c1c1c;
  }}
  body {{ margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; background: var(--bg); color: var(--text); padding: 24px; }}
  .topbar {{ display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 14px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  button {{ font: inherit; font-size: 12px; padding: 6px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--card); color: var(--text); cursor: pointer; }}
  .meta {{ color: var(--muted); font-size: 12px; margin-bottom: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 16px; }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }}
  .kpis {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin: 12px 0; }}
  .kpi {{ border: 1px solid var(--border); border-radius: 6px; padding: 8px; font-size: 11px; }}
  .kpi strong {{ display: block; font-size: 15px; margin-top: 2px; }}
  .badge {{ font-size: 10px; padding: 2px 7px; border-radius: 999px; border: 1px solid var(--border); text-transform: uppercase; }}
  .ok {{ color: var(--ok); border-color: var(--ok); }}
  .warn {{ color: var(--warn); border-color: var(--warn); }}
  .bcc {{ color: var(--accent); }}
  .bccx {{ color: var(--accent-x); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 11px; margin-top: 10px; }}
  th, td {{ text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--muted); font-weight: 600; }}
  @media (max-width:600px) {{ table {{ display:block; overflow-x:auto; }} h1 {{ overflow-wrap:anywhere; }} }}
</style>
</head>
<body data-theme="dark">
  <div class="topbar">
    <div>
      <h1 style="margin:0;">MeshPress — <span class="bcc">BCC</span> &amp; <span class="bccx">BCCX</span> Live Telemetry</h1>
      <div class="meta" id="meta" style="margin:4px 0 0;"></div>
    </div>
    <div class="controls">
      <button id="exportJson" type="button">Download mesh.json</button>
      <button id="toggleTheme" type="button">Dark / Light</button>
    </div>
  </div>
  <div class="grid" id="chains"></div>
<script>
const BUNDLE = {data_json};
document.getElementById("meta").textContent =
  `Built ${{BUNDLE.generated_at_utc}} • ${{BUNDLE.privacy_policy}}`;

document.getElementById("toggleTheme").addEventListener("click", () => {{
  const cur = document.body.getAttribute("data-theme");
  document.body.setAttribute("data-theme", cur === "dark" ? "" : "dark");
}});

document.getElementById("exportJson").addEventListener("click", () => {{
  const blob = new Blob([JSON.stringify(BUNDLE, null, 2)], {{ type: "application/json" }});
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "mesh.json";
  a.click();
  URL.revokeObjectURL(url);
}});

function render() {{
  const root = document.getElementById("chains");
  root.innerHTML = "";

  for (const ticker of ["BCC", "BCCX"]) {{
    const p = BUNDLE.peers?.chains?.[ticker] || {{}};
    const h = BUNDLE.health?.chains?.[ticker] || {{}};
    const c = BUNDLE.connections?.[ticker] || {{}};

    const status = (h.status || "UNKNOWN").toUpperCase();
    const statusCls = status === "ONLINE" ? "ok" : "warn";
    const titleCls = ticker === "BCC" ? "bcc" : "bccx";
    const bestHeight = c.best_height ?? h.best_tip ?? p.consensus_height ?? 0;
    const consensusHeight = h.consensus_tip ?? p.consensus_height ?? bestHeight;
    const reach = p.reachable_count ?? h.reachable_count ?? 0;
    const probed = p.probed_count ?? h.probed_count ?? 0;
    const port = c.port ?? (ticker === "BCC" ? 9239 : 33089);

    const probes = (c.probes || []).map(pr => {{
      const ok = pr.tcp_ok ? `<span class="badge ok">ok</span>` : `<span class="badge warn">down</span>`;
      const lat = pr.latency_ms != null ? `${{pr.latency_ms}} ms` : "n/a";
      return `<tr><td>${{pr.endpoint}}</td><td>${{ok}}</td><td>${{lat}}</td><td>${{pr.height ?? "n/a"}}</td></tr>`;
    }}).join("");

    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <h2 style="margin-top:0;"><span class="${{titleCls}}">${{ticker}}</span> <span class="badge">:${{port}}</span> <span class="badge ${{statusCls}}">${{status}}</span></h2>
      <div class="kpis">
        <div class="kpi">Best Height<strong>${{Number(bestHeight).toLocaleString()}}</strong></div>
        <div class="kpi">Consensus<strong>${{Number(consensusHeight).toLocaleString()}}</strong></div>
        <div class="kpi">Reachable<strong>${{reach}} / ${{probed}}</strong></div>
      </div>
      <table>
        <thead><tr><th>Endpoint</th><th>State</th><th>Latency</th><th>Height</th></tr></thead>
        <tbody>${{probes || '<tr><td colspan="4" class="meta">No probe entries in connections.json yet.</td></tr>'}}</tbody>
      </table>`;
    root.appendChild(card);
  }}
}}
render();
</script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="MeshPress CI telemetry renderer")
    parser.add_argument("--peers", default="p2p-seed/peers.json")
    parser.add_argument("--health", default="network-status/health.json")
    parser.add_argument("--connections", default="network-status/connections.json")
    parser.add_argument("--out", default="mesh-press/dist")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    bundle = {
        "service": "chainConnect.network/MeshPress",
        "version": "1.0.0",
        "privacy_policy": "Rendered in CI from public mesh JSON telemetry only. Zero blk0001.dat, zero wallet.dat, zero IP retention.",
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "peers": load_json(Path(args.peers)),
        "health": load_json(Path(args.health)),
        "connections": load_json(Path(args.connections)),
    }

    json_path = out_dir / "mesh.json"
    html_path = out_dir / "index.html"
    sha_path = out_dir / "mesh.sha256"

    json_path.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8", newline="\n")
    html_path.write_text(render_html(bundle), encoding="utf-8", newline="\n")

    hashes = [
        f"{sha256_file(json_path)}  mesh.json",
        f"{sha256_file(html_path)}  index.html",
    ]
    sha_path.write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")

    print(f"MeshPress v1.0 written to {out_dir}/ (mesh.json, index.html, mesh.sha256)")


if __name__ == "__main__":
    main()
