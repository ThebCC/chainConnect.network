import json
import socket
import sys
from pathlib import Path


def split_host_port(entry: str) -> tuple[str, int]:
    item = entry.strip()
    if item.startswith("[") and "]:" in item:
        host, port_s = item[1:].split("]:", 1)
        return host, int(port_s)
    host, port_s = item.rsplit(":", 1)
    return host, int(port_s)


def check_tcp(host: str, port: int, timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main(seed_file: str) -> None:
    path = Path(seed_file)
    data = json.loads(path.read_text(encoding="utf-8"))
    candidates = list(data.get("relays", [])) + list(data.get("fallbacks", []))
    reachable = []

    for entry in candidates:
        try:
            host, port = split_host_port(entry)
        except ValueError:
            print(f"{entry:32s} -> INVALID")
            continue
        ok = check_tcp(host, port)
        print(f"{entry:32s} -> {'OK' if ok else 'DOWN'}")
        if ok:
            reachable.append(entry)

    if not reachable:
        sys.exit(1)


if __name__ == "__main__":
    default_seed = Path(__file__).resolve().parent.parent / "seeds" / "seeds-bcc.json"
    main(sys.argv[1] if len(sys.argv) > 1 else str(default_seed))
