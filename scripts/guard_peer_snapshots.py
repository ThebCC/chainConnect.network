#!/usr/bin/env python3
"""Keep the last good bootstrap files for any chain whose crawl found no peers."""
import json
import subprocess
from pathlib import Path

FILES = {"BCC": "p2p-seed/peers-bcc.dat", "BCCX": "p2p-seed/peers-bccx.dat"}


def files_to_restore(peers: dict) -> list:
    chains = peers.get("chains", {})
    empty = [c for c in FILES if int(chains.get(c, {}).get("reachable_count", 0)) == 0]
    if not empty:
        return []
    # nodes.txt lists both chains, so it is held back if either one failed.
    return [FILES[c] for c in empty] + ["p2p-seed/nodes.txt"]


def main() -> None:
    peers = json.loads(Path("p2p-seed/peers.json").read_text(encoding="utf-8"))
    restore = files_to_restore(peers)
    if restore:
        subprocess.run(["git", "checkout", "HEAD", "--", *restore], check=True)
    print("Kept previous:", ", ".join(restore) if restore else "nothing, both chains reachable")


if __name__ == "__main__":
    main()
