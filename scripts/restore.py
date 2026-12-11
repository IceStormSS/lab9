#!/usr/bin/env python3
"""Відновлення БД з gzip-копії з перевіркою цілісності."""
import argparse
import gzip
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backup", required=True,
                        help="шлях до db-YYYYmmdd-HHMMSS.sqlite.gz")
    parser.add_argument("--target", default="/data/db.sqlite")
    args = parser.parse_args()

    backup = Path(args.backup)
    target = Path(args.target)
    if not backup.exists():
        sys.exit(f"[restore] backup not found: {backup}")

    target.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.NamedTemporaryFile(
        suffix=".sqlite", dir=target.parent, delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)

    try:
        with gzip.open(backup, "rb") as fin, tmp_path.open("wb") as fout:
            shutil.copyfileobj(fin, fout)

        conn = sqlite3.connect(tmp_path)
        try:
            check = conn.execute("PRAGMA integrity_check;").fetchone()[0]
        finally:
            conn.close()
        if check != "ok":
            sys.exit(f"[restore] integrity check failed: {check}")

        if target.exists():
            safety = target.with_name(target.name + ".before-restore")
            shutil.copy2(target, safety)
            print(f"[restore] safety copy: {safety}")

        shutil.copy2(tmp_path, target)
        print(f"[restore] restored {backup.name} -> {target}")
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
