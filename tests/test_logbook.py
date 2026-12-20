import csv
import io
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_materials as files
import logbook as book
import note_sync as note
import notion_sync as mirror


class Ledger(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        book.init(self.home, "en", "UTC", True)
        self.db = book.connect(self.home)
        self.addCleanup(self.db.close)
        self.now = datetime(2032, 3, 1, 5, tzinfo=timezone.utc)
        self.job = {
            "company": "Example Works",
            "role": "Analyst",
            "ref": "R1",
            "stage": "submitted",
            "applied": "2032-02-25",
            "evidence": "Portal receipt",
            "url": "https://example.org/a",
        }
        self.put("a", self.job)

    def put(self, k, d):
        with self.db:
            book.record(self.db, k, d, self.now)

    def test_note_export_and_conflict(self):
        self.put("a", {"share": "yes", "search": "Example Works"})
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "sample.md"
            note.sync(self.db, self.home, out, self.now, "en", True)
            self.assertIn("Example Works", out.read_text(encoding="utf-8"))
            self.assertNotIn("Portal receipt", out.read_text(encoding="utf-8"))
            self.put("a", {"next": "Review"})
            note.sync(self.db, self.home, out, self.now, "en", True)
            out.write_text("notes", encoding="utf-8")
            self.assertRaises(
                ValueError, note.sync, self.db, self.home, out, self.now, "en", True
            )
            self.assertEqual(out.read_text(encoding="utf-8"), "notes")

    def test_note_rejects_unmanaged_files(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root) / "original.csv"
            out.write_text("keep", encoding="utf-8")
            self.assertRaises(
                ValueError, note.sync, self.db, self.home, out, self.now, "en", True
            )
            self.assertEqual(out.read_text(encoding="utf-8"), "keep")

    def test_private_defaults(self):
        self.assertEqual(book.settings(self.home)["mail"], "off")
        with patch.dict(os.environ, APPLY_LOGBOOK_HOME=str(book.ROOT / "tmp")):
            self.assertRaises(ValueError, book.workspace)
        self.assertRaises(ValueError, book.init, self.home, "zh", "UTC", True)
        self.assertEqual(list(mirror.shareable(self.db, self.now)), [])

    def test_duplicates_and_distinct_refs(self):
        self.assertRaises(ValueError, self.put, "b", {**self.job, "role": "analyst ii"})
        self.assertRaises(ValueError, self.put, "b", {**self.job, "ref": ""})
        self.put("b", {**self.job, "ref": "R2", "url": "https://example.org/b"})
        self.assertEqual(len(book.all_jobs(self.db)), 2)
        self.assertRaises(ValueError, self.put, "a", {"applied": "2032-02-21"})

    def test_manual_application_and_reply(self):
        self.put("a", {"reply": "automatic", "evidence": "Receipt"})
        self.assertFalse(book.snapshot(self.db, self.now)[1])
        self.assertRaises(ValueError, self.put, "a", {"reply": "human"})
        self.put(
            "a",
            {"reply": "human", "stage": "interview", "evidence": "Interview request"},
        )
        data, alerts = book.snapshot(self.db, self.now)
        self.assertEqual(data["a"][4], "2032-02-25")
        self.assertEqual(len(alerts), 1)
        book.acknowledge(self.db, list(alerts), self.now)
        self.put("a", {"next": "Reply"})
        self.assertFalse(book.snapshot(self.db, self.now)[1])
        self.put(
            "a",
            {"appointment": "2032-03-04T11:00:00+01:00", "evidence": "Changed slot"},
        )
        self.assertTrue(book.snapshot(self.db, self.now)[1])
        self.assertRaises(ValueError, book.acknowledge, self.db, list(alerts), self.now)

    def test_unconfirmed(self):
        with self.assertRaises(ValueError):
            self.put(
                "b",
                {
                    "company": "Sample",
                    "role": "QA",
                    "stage": "submitted",
                    "evidence": "Confirmation",
                },
            )
        self.put(
            "b", {"company": "Sample", "role": "QA", "stage": "blocked", "share": "yes"}
        )
        self.assertEqual(list(mirror.shareable(self.db, self.now)), [])
        self.assertRaises(ValueError, self.put, "b", {"applied": "2032-02-02"})

    def test_windows(self):
        book.task(self.db, "a", "t", "Test", "2032-03-05T05:00:00+00:00", self.now)
        for hours, stage in [
            (0, "new"),
            (24, "72h"),
            (72, "24h"),
            (90, "6h"),
            (97, "overdue"),
        ]:
            now = self.now + timedelta(hours=hours)
            a = book.snapshot(self.db, now)[1]
            self.assertEqual([v[2] for v in a.values()], [stage])
            book.acknowledge(self.db, list(a), now)
            self.assertFalse(book.snapshot(self.db, now)[1])

    def test_reschedule(self):
        book.task(self.db, "a", "r", "RSVP", "2032-03-02", self.now)
        old = book.snapshot(self.db, self.now)[1]
        book.task(self.db, "a", "r", "RSVP", "2032-03-04", self.now)
        self.assertRaises(ValueError, book.acknowledge, self.db, list(old), self.now)
        self.assertEqual(len(book.snapshot(self.db, self.now)[1]), 1)
        book.task(self.db, "a", "r", "", "", self.now, True)
        self.assertFalse(book.snapshot(self.db, self.now)[1])

    def test_missing_and_date_only(self):
        book.task(self.db, "a", "one", "Contact team", "", self.now)
        book.task(self.db, "a", "two", "Test", "2032-03-01", self.now)
        data, alerts = book.snapshot(self.db, self.now)
        self.assertEqual(data["a"][6:8], ["2032-03-01", "Test / Contact team"])
        self.assertEqual({v[2] for v in alerts.values()}, {"unknown", "today"})
        self.assertRaises(ValueError, book.when, "2032-03-01T06:00:00")
        self.put(
            "a", {"stage": "rejected", "reply": "decision", "evidence": "Decision"}
        )
        data, alerts = book.snapshot(self.db, self.now)
        self.assertEqual(data["a"][6:8], ["", ""])
        self.assertEqual(len(alerts), 1)

    def test_escaping(self):
        self.put(
            "a",
            {
                "role": "=1+1",
                "summary": "<script>alert(0)</script>",
                "search": "**match**|test",
            },
        )
        book.export(self.home, book.snapshot(self.db, self.now)[0], "zh")
        buf = (self.home / "applications.csv").read_text(encoding="utf-8-sig")
        data = list(csv.reader(io.StringIO(buf)))
        self.assertEqual(data[1][2], "'=1+1")
        self.assertEqual(data[1][3], "已确认投递")
        self.assertNotIn(
            "<script>alert", (self.home / "index.html").read_text(encoding="utf-8")
        )
        self.assertNotIn("Portal receipt", buf)
        self.assertIn(
            "\\|test", (self.home / "applications.md").read_text(encoding="utf-8")
        )

    def test_private_url_and_label(self):
        for url in [
            "javascript:alert(1)",
            "https://example.org/?token=example",
            "https://user@example.org/",
        ]:
            self.assertRaises(ValueError, book.valid_url, url)
        self.put("a", {"share": "yes", "next": "Write to test@example.invalid"})
        with self.assertRaises(ValueError):
            list(mirror.shareable(self.db, self.now))

    def test_mail_match(self):
        p = self.home / "cv.pdf"
        p.write_bytes(b"test file")
        msg = EmailMessage()
        msg["From"] = "test@example.invalid"
        msg["To"] = "jobs@example.invalid"
        msg["Subject"] = "Role"
        msg.set_content("Example only")
        msg.add_attachment(
            p.read_bytes(), maintype="application", subtype="pdf", filename=p.name
        )
        draft = self.home / "msg.eml"
        draft.write_bytes(msg.as_bytes())
        files.check_draft(draft, [p], msg["From"], msg["To"])
        self.assertRaises(
            ValueError, files.check_draft, draft, [p], "other@example.invalid"
        )
        p.write_bytes(b"new version")
        self.assertRaises(ValueError, files.check_draft, draft, [p])


class FakeNotion:
    def __init__(self, names):
        self.schema = {k: {"type": t} for k, t in zip(names, mirror.TYPES)}
        self.pages = {}
        self.writes = []

    def __call__(self, verb, path, body=None):
        if path.startswith("data_sources/") and verb == "GET":
            return {"properties": self.schema}
        if path.endswith("/query"):
            return {"has_more": False, "results": list(self.pages.values())}
        if verb == "GET":
            return self.pages[path.split("/")[1]]
        self.writes.append(verb)
        pid = str(len(self.pages) + 1) if verb == "POST" else path.split("/")[1]
        props = body["properties"]
        for name, val in props.items():
            t = self.schema[name]["type"]
            if t in ("title", "rich_text"):
                val[t] = [{"plain_text": p["text"]["content"]} for p in val[t]]
        self.pages[pid] = {"id": pid, "properties": props}
        return self.pages[pid]


class Sync(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.db = book.connect(Path(td.name))
        self.addCleanup(self.db.close)
        self.now = datetime.now(timezone.utc)
        self.names = book.LABELS["en"]
        self.service = FakeNotion(self.names)
        self.put(
            {
                "company": "Example",
                "role": "Artist",
                "applied": "2020-02-03",
                "stage": "sent",
                "evidence": "Sent folder",
                "share": "yes",
            }
        )

    def put(self, d):
        with self.db:
            book.record(self.db, "e", d, self.now)

    def sync(self, write=True):
        mirror.sync(self.db, self.now, "test", self.names, self.service, write)

    def test_sync_idempotence_and_conflict(self):
        self.sync(False)
        self.assertEqual(self.service.writes, [])
        self.sync()
        self.sync()
        self.put({"next": "Check mail"})
        self.sync()
        self.assertEqual(self.service.writes, ["POST", "PATCH"])
        self.service.pages["1"]["properties"]["Role"]["rich_text"][0]["plain_text"] = (
            "New role"
        )
        self.assertRaises(ValueError, self.sync)
        self.assertEqual(self.service.writes, ["POST", "PATCH"])

    def test_missing_page(self):
        self.sync()
        self.service.pages.clear()
        self.assertRaises(ValueError, self.sync)

    def test_invalid_schema(self):
        del self.service.schema["Company"]
        self.assertRaises(ValueError, self.sync)
        self.assertFalse(self.service.writes)


if __name__ == "__main__":
    unittest.main()
