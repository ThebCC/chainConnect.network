from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .client import CHAINS, ChainConnectClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="chainconnect_sdk", description="Headless CLI for BCC/BCCX via chainconnect.network")
    sub = parser.add_subparsers(dest="cmd", required=True)

    for name in ("probe", "conf", "manifest"):
        p = sub.add_parser(name)
        p.add_argument("--chain", choices=list(CHAINS.keys()), default="BCC")
        p.add_argument("--seed-file", help="Optional JSON seed manifest")
        p.add_argument("--connect-timeout", type=float, default=6.0)
        p.add_argument("--io-timeout", type=float, default=5.0)
        p.add_argument("--json", action="store_true")
        if name == "manifest":
            p.add_argument("--out", required=True, help="Output JSON path")

    args = parser.parse_args(argv)
    client = ChainConnectClient(connect_timeout=args.connect_timeout, io_timeout=args.io_timeout)
    report = client.probe_chain(args.chain, seed_file=args.seed_file)

    if args.cmd == "probe":
        if args.json:
            sys.stdout.write(json.dumps(report, indent=2) + "\n")
        else:
            sys.stdout.write(
                f"{report['chain']} :{report['port']} best_height={report['best_height']} "
                f"verified={report['verified_endpoints']}\n"
            )
        return 0

    if args.cmd == "conf":
        sys.stdout.write(client.render_conf(args.chain, report))
        return 0

    if args.cmd == "manifest":
        doc = client.build_manifest(args.chain, report)
        Path(args.out).write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        if args.json:
            sys.stdout.write(json.dumps(doc, indent=2) + "\n")
        else:
            sys.stdout.write(f"Wrote {args.out}\n")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
