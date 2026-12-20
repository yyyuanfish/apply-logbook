"""Compare final PDF files with a local email draft. Never sends or uploads."""

import argparse
import os
import re
import subprocess
import sys
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses
from pathlib import Path


def check_draft(path, files, sender=None, recipient=None):
    msg = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
    if not msg.get("Subject", "").strip():
        raise ValueError("No subject.")
    if msg.get_all("cc") or msg.get_all("bcc"):
        raise ValueError("Review extra recipients manually.")
    for name, expected in (("From", sender), ("To", recipient)):
        people = [m.casefold() for _, m in getaddresses(msg.get_all(name, []))]
        if (
            len(people) != 1
            or "@" not in people[0]
            or (expected and [expected.casefold()] != people)
        ):
            raise ValueError("Check the " + name + " address.")
    parts = [
        p
        for p in msg.walk()
        if p.get_filename() or p.get_content_disposition() == "attachment"
    ]
    if len(parts) != len(files) or len({f.name for f in files}) != len(files):
        raise ValueError("Review missing, extra or duplicate attachments.")
    for f in files:
        found = [p for p in parts if p.get_filename() == f.name]
        if len(found) != 1 or found[0].get_payload(decode=True) != f.read_bytes():
            raise ValueError("Mismatched attachment: " + f.name)


def check_pdf(f, expected=None):
    if f.suffix.casefold() != ".pdf":
        raise ValueError("Supply final PDFs only.")

    def extract(cmd):
        return subprocess.check_output(
            cmd, input=f.read_bytes(), env={**os.environ, "LC_ALL": "C"}, timeout=40
        ).decode("utf-8", errors="replace")

    m = re.search(r"^Pages:\s+(\d+)", extract(["pdfinfo", "-"]), re.MULTILINE)
    if not m:
        raise ValueError("Could not determine page count.")
    count = int(m[1])
    if expected is not None and count != expected:
        raise ValueError(f"{f.name} has {count} pages, expected {expected}.")
    for i in range(1, count + 1):
        s = extract(["pdftotext", "-f", str(i), "-l", str(i), "-", "-"])
        if not any(c.isalpha() for c in s):
            raise ValueError(f"{f.name} page {i}: no readable text. Inspect manually.")
    print(f.name, count, "page(s)")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cv", type=Path)
    p.add_argument("--pages", type=int, help="Expected CV length when specified")
    p.add_argument("--letter", type=Path)
    p.add_argument("--draft", type=Path)
    p.add_argument("--sender")
    p.add_argument("--recipient")
    a = p.parse_args()
    if (a.sender or a.recipient) and not a.draft:
        p.error("--sender and --recipient need --draft")
    check_pdf(a.cv, a.pages)
    if a.letter:
        check_pdf(a.letter)
    if a.draft:
        check_draft(
            a.draft, [a.cv] + ([a.letter] if a.letter else []), a.sender, a.recipient
        )
        print(
            "Draft attachment bytes match. Check the live sender and recipient before sending."
        )
    print("Inspect the rendered layout and language manually.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"Material check: {exc}")
