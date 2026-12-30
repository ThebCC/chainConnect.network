#!/usr/bin/env python3
"""Copy the Deck into the site and write status.json and llms.txt from public sweep data."""
import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://thebcc.github.io/chainConnect.network"
FIELDS = ("status", "consensus_height", "reachable_count", "probed_count", "last_block_time_utc",
          "last_block_age_seconds", "quiet_after_seconds", "stalled_after_seconds", "alerts")


def build_status(health: dict, summary: dict) -> dict:
    chains = {}
    for ticker, chain in health.get("chains", {}).items():
        out = {key: chain[key] for key in FIELDS if key in chain}
        out["tip_hash"] = summary.get("chains", {}).get(ticker, {}).get("latest_hash")
        chains[ticker] = out
    return {"schema": "chainconnect.status/1", "generated_at_utc": health.get("updated_at_utc"), "chains": chains}


LLMS = f"""# chainConnect.network
> Watch-only public data for BitconnectCoin (BCC) and BitconnectX (BCCX). Refreshed by scheduled sweeps.

## Data
- [status.json]({BASE}/status.json): height, tip hash, block age and alerts per chain
- [headers-bcc.json]({BASE}/explorer/headers-bcc.json): newest BCC headers, newest first
- [headers-bccx.json]({BASE}/explorer/headers-bccx.json): newest BCCX headers, newest first
- [history.jsonl]({BASE}/feeds/history.jsonl): one line per sweep

## Verifying
- A block hash is Scrypt(header, salt=header, n=1024, r=1, p=1, 32 bytes), shown byte-reversed.
- Each header's prev_hash must equal the hash of the one before it.
- This checks the copy is intact, not network consensus: recent blocks are proof of stake (nonce 0) and headers alone cannot prove them.
- If status.json.sig exists: ssh-keygen -Y verify -f allowed_signers -I chainconnect.network -n chainconnect -s status.json.sig < status.json
- allowed_signers served from the same site proves nothing by itself; compare the key with one you already trust.
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", default="_site")
    site = Path(parser.parse_args().site)
    read = lambda rel: json.loads((ROOT / rel).read_text(encoding="utf-8"))
    status = build_status(read("network-status/health.json"), read("block-explorer/data/summary.json"))
    shutil.copytree(ROOT / "deck", site / "deck", dirs_exist_ok=True)
    (site / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8", newline="\n")
    (site / "llms.txt").write_text(LLMS, encoding="utf-8", newline="\n")
    print("Deck, status.json and llms.txt written")


if __name__ == "__main__":
    main()
