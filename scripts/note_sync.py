"""Mirror opted-in rows into one dedicated, user-selected Markdown or CSV file."""

import argparse
import os
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime
from pathlib import Path

import logbook as book
from notion_sync import shareable


def sync(db, home, target, now, lang, apply=False):
    if not target.is_absolute() or target.is_symlink():
        raise ValueError("Choose an absolute, non-symlink path.")
    target = target.resolve()
    if target.suffix.lower() not in {".md", ".csv"} or not target.parent.is_dir():
        raise ValueError("Choose a .md or .csv in an existing private folder.")
    if target.is_relative_to(book.ROOT) or target.is_relative_to(home):
        raise ValueError(
            "Keep this mirror outside the repository and local database folder."
        )
    with db:
        db.execute("BEGIN IMMEDIATE")
        rows = {r[0]: r for r in shareable(db, now)}
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            book.export(Path(tmp), rows, lang)
            data = (Path(tmp) / ("applications" + target.suffix.lower())).read_bytes()
        key = "file:" + book.token(str(target))
        saved = db.execute(
            "SELECT checksum FROM mirrors WHERE dest=? AND k='file'", (key,)
        ).fetchone()
        existing = target.read_bytes() if target.exists() else None
        if existing is None and saved:
            raise ValueError("Mirror missing. Check the destination.")
        if (
            existing is not None
            and existing != data
            and (not saved or saved[0] != book.token(existing.hex()))
        ):
            raise ValueError(
                "Unmanaged file or manual edits. Keep it and choose another filename."
            )
        print(len(rows), "rows |", target)
        if not apply:
            print(data.decode("utf-8-sig"))
            return
        if existing is None:
            with target.open("xb") as f:
                f.write(data)
        elif existing != data:
            if target.read_bytes() != existing:
                raise ValueError("File changed. Check it before retrying.")
            book.atomic(target, data.decode("utf-8"))
        if target.read_bytes() != data:
            raise ValueError("Mirror read-back failed.")
        db.execute(
            "INSERT OR REPLACE INTO mirrors VALUES(?,?,?,?)",
            (key, "file", "", book.token(data.hex())),
        )
        print("verified")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--to", required=True, type=Path)
    p.add_argument("--apply", action="store_true")
    args = p.parse_args()
    home = book.workspace()
    cfg = book.settings(home)
    with closing(book.connect(home)) as db:
        sync(
            db,
            home,
            args.to.expanduser(),
            datetime.now(book.zone(cfg["timezone"])),
            cfg["language"],
            args.apply,
        )


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (ValueError, OSError, sqlite3.Error) as exc:
        sys.exit(f"ApplyLogbook: {exc}")
