#!/usr/bin/env python3
"""Резервне копіювання SQLite через online backup API + gzip + retention."""
import argparse
import gzip
import shutil
import sqlite3
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path


def make_backup(source: Path, dest_dir: Path, keep: int) -> Path:
    if not source.exists():
        sys.exit(f"[backup] database not found: {source}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    final_path = dest_dir / f"db-{stamp}.sqlite.gz"

    with tempfile.NamedTemporaryFile(
        suffix=".sqlite", dir=dest_dir, delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        src = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=10)
        dst = sqlite3.connect(tmp_path, timeout=10)
        try:
            src.backup(dst)
            dst.commit()
            check = dst.execute("PRAGMA integrity_check;").fetchone()[0]
            if check != "ok":
                sys.exit(f"[backup] integrity check failed: {check}")
        finally:
            dst.close()
            src.close()

        with tmp_path.open("rb") as fin, gzip.open(final_path, "wb") as fout:
            shutil.copyfileobj(fin, fout)
    finally:
        tmp_path.unlink(missing_ok=True)

    backups = sorted(dest_dir.glob("db-*.sqlite.gz"))
    if keep > 0:
        for old in backups[:-keep]:
            old.unlink()
            print(f"[backup] removed old backup: {old.name}")

    print(f"[backup] created: {final_path} ({final_path.stat().st_size} bytes)")
    return final_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="/data/db.sqlite")
    parser.add_argument("--dest", default="/backups")
    parser.add_argument("--keep", type=int, default=14,
                        help="скільки останніх копій зберігати (0 — усі)")
    parser.add_argument("--loop", type=int, default=0,
                        help="інтервал у секундах; 0 — один запуск")
    args = parser.parse_args()

    while True:
        make_backup(Path(args.source), Path(args.dest), args.keep)
        if args.loop <= 0:
            break
        time.sleep(args.loop)


if __name__ == "__main__":
    main()
