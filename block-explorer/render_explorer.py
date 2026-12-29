#!/usr/bin/env python3
"""Render a static, searchable P2P header explorer bundle from rolling JSONL indexes."""

import argparse
import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: Path, limit: int = 500) -> list:
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return list(reversed(rows[-limit:]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", default="block-explorer/data")
    parser.add_argument("--out-dir", default="block-explorer/dist")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    summary_path = data_dir / "summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.is_file() else {"chains": {}}

    bcc_headers = load_jsonl(data_dir / "headers-bcc.jsonl")
    bccx_headers = load_jsonl(data_dir / "headers-bccx.jsonl")

    (out_dir / "headers-bcc.json").write_text(json.dumps(bcc_headers, indent=2) + "\n", encoding="utf-8")
    (out_dir / "headers-bccx.json").write_text(json.dumps(bccx_headers, indent=2) + "\n", encoding="utf-8")

    payload = json.dumps({"summary": summary, "BCC": bcc_headers, "BCCX": bccx_headers}).replace("</", "<\\/")

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>chainConnect P2P Header Explorer</title>
<style>
  body {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; background: #000000; color: #eeeeee; margin: 0; padding: 24px; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 16px 0; }}
  input, button {{ font: inherit; padding: 8px 12px; border-radius: 6px; border: 1px solid #3a3a3a; background: #121212; color: #eeeeee; }}
  input {{ min-width: 320px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th, td {{ text-align: left; padding: 8px 6px; border-bottom: 1px solid #2a2a2a; word-break: break-all; }}
  th {{ color: #b0b0b0; }}
  .meta {{ color: #b0b0b0; font-size: 12px; }}
</style>
</head>
<body>
  <h1 style="margin:0;">chainConnect P2P Header Explorer</h1>
  <div class="meta" id="meta"></div>
  <div class="meta" id="sync"></div>
  <div class="controls">
    <button type="button" data-chain="BCC">BCC Headers</button>
    <button type="button" data-chain="BCCX">BCCX Headers</button>
    <input id="q" type="search" placeholder="Filter by height, hash, prev_hash, timestamp, or endpoint..." />
  </div>
  <table>
    <thead><tr><th>Height</th><th>Hash</th><th>Prev Hash</th><th>Timestamp (UTC)</th><th>Bits</th><th>Source</th></tr></thead>
    <tbody id="rows"></tbody>
  </table>
<script>
const DATA = {payload};
let active = "BCC";
document.getElementById("meta").textContent = `Generated ${{DATA.summary.generated_at_utc || "n/a"}} • ${{DATA.summary.privacy || ""}}`;

function draw() {{
  const c = (DATA.summary.chains || {{}})[active] || {{}};
  document.getElementById("sync").textContent = c.synced === false && c.tip_height
    ? `${{active}}: not up to date. Showing up to block ${{c.tip_height}}${{c.peer_height ? " of " + c.peer_height : ""}}.`
    : "";
  const term = document.getElementById("q").value.trim().toLowerCase();
  const rows = (DATA[active] || []).filter(r => !term || JSON.stringify(r).toLowerCase().includes(term));
  document.getElementById("rows").innerHTML = rows.map(r => `
    <tr>
      <td>${{r.height ?? ""}}</td>
      <td>${{r.hash}}</td>
      <td>${{r.prev_hash}}</td>
      <td>${{r.timestamp_utc}}</td>
      <td>${{r.bits}}</td>
      <td>${{r.source_endpoint || ""}}</td>
    </tr>
  `).join("") || '<tr><td colspan="6" class="meta">No headers indexed yet.</td></tr>';
}}

document.querySelectorAll("button[data-chain]").forEach(btn => {{
  btn.addEventListener("click", () => {{ active = btn.dataset.chain; draw(); }});
}});
document.getElementById("q").addEventListener("input", draw);
draw();
</script>
</body>
</html>
"""
    index_path = out_dir / "index.html"
    index_path.write_text(html, encoding="utf-8", newline="\n")

    manifest = []
    for name in ("index.html", "headers-bcc.json", "headers-bccx.json"):
        p = out_dir / name
        manifest.append(f"{sha256_file(p)}  {name}")
    (out_dir / "explorer.sha256").write_text("\n".join(manifest) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
