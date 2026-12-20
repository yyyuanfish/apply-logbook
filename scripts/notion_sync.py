"""One-way, opt-in Notion mirror. No deletion. Preview is local by default."""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import uuid
from contextlib import closing
from datetime import datetime

import logbook as book

TYPES = [
    "rich_text",
    "title",
    "rich_text",
    "rich_text",
    "date",
    "rich_text",
    "date",
    "rich_text",
    "url",
    "rich_text",
    "rich_text",
]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def notion(method, path, body=None):
    secret = os.environ.get("NOTION_TOKEN", "").strip()
    if not secret:
        raise ValueError("Set NOTION_TOKEN privately in the running process.")
    req = urllib.request.Request(
        "https://api.notion.com/v1/" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": "Bearer " + secret,
            "Notion-Version": "2025-09-03",
            "Content-Type": "application/json",
        },
    )
    time.sleep(0.38)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        raise ValueError(
            f"Notion HTTP {e.code}. Check sharing, ID and schema before retrying."
        ) from None
    except (OSError, ValueError):
        raise ValueError(
            "Notion unavailable or response unclear. Inspect remote rows before retrying."
        ) from None


def source_id():
    try:
        return str(uuid.UUID(os.environ.get("NOTION_DATA_SOURCE", "")))
    except ValueError:
        raise ValueError(
            "Set NOTION_DATA_SOURCE to the target data source UUID."
        ) from None


def shareable(db, now):
    rows = book.snapshot(db, now)[0]
    for k, j in book.all_jobs(db).items():
        if j["share"] != "yes" or not j["applied"] or not j["evidence"]:
            continue
        row = rows[k]
        book.valid_url(row[8])
        for i, s in enumerate(row):
            if len(s) > 1000 or (
                i != 8
                and re.search(r"@|://|[\r\n\t]|(?:\d[ -]?){10,}|[/\\]Users[/\\]", s)
            ):
                raise ValueError("Review shareable field on " + k)
        yield row


def pack(names, row):
    out = {}
    for name, typ, s in zip(names, TYPES, row):
        if typ == "date":
            v = {"start": s} if s else None
        elif typ == "url":
            v = s or None
        else:
            v = [{"text": {"content": s}}] if s else []
        out[name] = {typ: v}
    return out


def unpack(names, page):
    out = []
    for name, typ in zip(names, TYPES):
        v = page["properties"][name][typ]
        if typ == "date":
            if v and (v.get("end") or len(v["start"]) != 10):
                raise ValueError("Date precision differs. Review the row manually.")
            s = v["start"] if v else ""
        elif typ == "url":
            s = v or ""
        else:
            s = "".join(piece["plain_text"] for piece in v)
        out.append(s)
    return out


def inventory(request, dest, names):
    props = request("GET", "data_sources/" + dest)["properties"]
    invalid = [
        name for name, t in zip(names, TYPES) if props.get(name, {}).get("type") != t
    ]
    if invalid:
        raise ValueError("Missing or mismatched columns: " + ", ".join(invalid))
    old = {}
    body = {"page_size": 100}
    while True:
        page = request("POST", f"data_sources/{dest}/query", body)
        for hit in page["results"]:
            row = unpack(names, hit)
            if not row[0] or row[0] in old:
                raise ValueError(
                    "Blank or duplicate tracker key. Reconcile before writing."
                )
            old[row[0]] = (hit["id"], row)
        if not page["has_more"]:
            return old
        body["start_cursor"] = page["next_cursor"]


def sync(db, now, dest, names, request=notion, write=False):
    # One writer per private workspace. Re-check each page before replacing plain fields.
    with db:
        db.execute("BEGIN IMMEDIATE")
        desired = list(shareable(db, now))
        remote = inventory(request, dest, names)
        plans = []
        for row in desired:
            k = row[0]
            rec = db.execute(
                "SELECT page,checksum FROM mirrors WHERE dest=? AND k=?", (dest, k)
            ).fetchone()
            if k in remote:
                pid, was = remote[k]
                if rec and rec[0] != pid:
                    raise ValueError(f"Page changed for {k}. Reconcile manually.")
                if was == row:
                    mode = "matched"
                elif not rec or rec[1] != book.token(was):
                    raise ValueError(
                        f"Remote edits on {k}. Merge locally and check again."
                    )
                else:
                    mode = "update"
            else:
                if rec or any(
                    [book.norm(s) for s in other[1:3]]
                    == [book.norm(s) for s in row[1:3]]
                    for _, other in remote.values()
                ):
                    raise ValueError(
                        f"Missing or renamed key {k}. Inspect before creating another page."
                    )
                mode, pid = "create", None
            plans.append((mode, pid, row))
        for mode, pid, row in plans:
            k = row[0]
            print(mode, k)
            if not write:
                continue
            body = {"properties": pack(names, row)}
            if mode == "create":
                body["parent"] = {"type": "data_source_id", "data_source_id": dest}
                pid = request("POST", "pages", body)["id"]
            elif mode == "update":
                latest = request("GET", "pages/" + pid)
                if (
                    latest.get("archived")
                    or latest.get("in_trash")
                    or unpack(names, latest) != remote[k][1]
                ):
                    raise ValueError(f"Refresh remote edits for {k}.")
                request("PATCH", "pages/" + pid, body)
            verified = request("GET", "pages/" + pid)
            if (
                verified.get("archived")
                or verified.get("in_trash")
                or unpack(names, verified) != row
            ):
                raise ValueError(
                    f"Read-back failed for {k}. Inspect the target before retry."
                )
            db.execute(
                "INSERT OR REPLACE INTO mirrors VALUES(?,?,?,?)",
                (dest, k, pid, book.token(row)),
            )
            print("verified", k)
    return len(plans)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument(
        "--check",
        action="store_true",
        help="Read the configured data source and show a plan",
    )
    g.add_argument(
        "--apply",
        action="store_true",
        help="Write reviewed records and verify each page",
    )
    g.add_argument(
        "--schema", choices=["zh", "en"], help="Print required property names and types"
    )
    args = p.parse_args()
    if args.schema:
        for n, t in zip(book.LABELS[args.schema], TYPES):
            print(n, t, sep="\t")
        return
    home = book.workspace()
    cfg = book.settings(home)
    now = datetime.now(book.zone(cfg["timezone"]))
    names = book.LABELS[cfg["language"]]
    with closing(book.connect(home)) as db:
        if not (args.check or args.apply):
            preview = [dict(zip(names, r)) for r in shareable(db, now)]
            print(json.dumps(preview, ensure_ascii=False, indent=2))
            return
        print("Rows:", sync(db, now, source_id(), names, write=args.apply))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
        sys.exit(f"ApplyLogbook: {exc}")
