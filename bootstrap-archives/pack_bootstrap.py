#!/usr/bin/env python3
"""
chainConnect.network — Safe Blockchain Bootstrap Packager
Packages blk*.dat and txleveldb/ (or blocks/ + chainstate/) into a wallet-free .zip
archive and prints its SHA-256 checksum for verification.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def _default_data_dir(chain: str) -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        base = Path(appdata)
    elif os.name == "posix" and Path.home().joinpath("Library", "Application Support").exists():
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home()

    if chain.lower() in {"bccx", "bitconnectx"}:
        return base / ("BitConnectX" if appdata else ".bitconnectx")
    return base / ("BitConnect" if appdata else ".bitconnect")


def _is_wallet_locked(data_dir: Path) -> bool:
    lock_file = data_dir / ".lock"
    if not lock_file.exists():
        return False
    try:
        with lock_file.open("rb") as handle:  # read-only: nothing is created or changed
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.lockf(handle.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
        return False
    except OSError:
        return True


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def pack_bootstrap(data_dir: Path, out_dir: Path, chain: str) -> Path:
    if not data_dir.exists():
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    if _is_wallet_locked(data_dir):
        raise RuntimeError(
            f"Active wallet lock detected in {data_dir}. "
            "Close bitconnect-qt / bitconnectd cleanly before packaging so LevelDB is consistent."
        )

    blk_files = sorted(data_dir.glob("blk*.dat"))
    db_dirs = [d for d in (data_dir / "txleveldb", data_dir / "blocks", data_dir / "chainstate") if d.is_dir()]

    if not blk_files:
        raise FileNotFoundError(f"No blk*.dat files found in {data_dir}")

    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    archive_name = f"{chain.lower()}-bootstrap-{stamp}.zip"
    archive_path = out_dir / archive_name

    print(f"[chainConnect Bootstrap] Packaging {data_dir} -> {archive_path}")
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zf:
        for blk in blk_files:
            print(f"  + {blk.name} ({blk.stat().st_size / (1024 * 1024):.1f} MB)")
            zf.write(blk, arcname=blk.name)

        for db_dir in db_dirs:
            file_count = 0
            for root, _dirs, files in os.walk(db_dir):
                for fname in sorted(files):
                    if fname.upper() == "LOCK":
                        continue
                    full_path = Path(root) / fname
                    rel_path = full_path.relative_to(data_dir)
                    zf.write(full_path, arcname=str(rel_path))
                    file_count += 1
            print(f"  + {db_dir.name}/ ({file_count} files)")

    digest = _sha256_file(archive_path)
    size_mb = archive_path.stat().st_size / (1024 * 1024)
    print(f"\n[chainConnect Bootstrap] Done! Archive size: {size_mb:.2f} MB")
    print(f"SHA256: {digest}  {archive_name}")
    return archive_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Package a clean, wallet-free BCC/BCCX bootstrap archive")
    parser.add_argument("--chain", default="bcc", choices=["bcc", "bccx"], help="Target chain (bcc or bccx)")
    parser.add_argument("--data-dir", type=Path, default=None, help="Path to wallet data directory")
    parser.add_argument("--out-dir", type=Path, default=Path.cwd(), help="Output directory for .zip archive")
    args = parser.parse_args()

    target_dir = args.data_dir if args.data_dir is not None else _default_data_dir(args.chain)
    pack_bootstrap(target_dir, args.out_dir, args.chain)


if __name__ == "__main__":
    main()
