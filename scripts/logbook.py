"""ApplyLogbook. Private, offline application ledger and reminder queue."""

import argparse
import csv
import hashlib
import html
import io
import json
import os
import re
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1]
STAGES = (
    "lead",
    "prepared",
    "blocked",
    "sent",
    "submitted",
    "review",
    "assessment",
    "interview",
    "offer",
    "rejected",
    "withdrawn",
    "closed",
)
ENDED = {"rejected", "withdrawn", "closed"}
REPLIES = ("unknown", "none", "automatic", "human", "decision")
FIELDS = (
    "company",
    "role",
    "ref",
    "stage",
    "applied",
    "reply",
    "next",
    "url",
    "search",
    "summary",
    "evidence",
    "appointment",
    "share",
)
LABELS = {
    "en": [
        "Key",
        "Company",
        "Role",
        "Stage",
        "Applied",
        "Reply",
        "Deadline",
        "Next step",
        "Job URL",
        "Mail search",
        "Job summary",
    ],
    "zh": [
        "编号",
        "公司",
        "职位",
        "进度",
        "投递日期",
        "回复",
        "截止日期",
        "下一步",
        "职位链接",
        "邮件检索",
        "岗位摘要",
    ],
}
ZH = dict(
    zip(
        STAGES + REPLIES,
        (
            "线索",
            "已准备",
            "受阻",
            "邮件已发",
            "已确认投递",
            "审核中",
            "测评",
            "面试",
            "录用通知",
            "未录用",
            "已撤回",
            "已关闭",
            "未核实",
            "已查未回复",
            "自动回执",
            "人工回复",
            "结果通知",
        ),
    )
)
QUESTIONS = [
    (
        "targets",
        "Which roles, locations, work arrangements and exclusions matter?",
        "想找哪些岗位、地点和工作形式？哪些情况跳过？",
    ),
    ("sources", "Where should the assistant look for openings?", "从哪些渠道找职位？"),
    (
        "materials",
        "Which private CV files, languages and formats should it use?",
        "简历模板的私有路径、语言和格式要求是什么？",
    ),
    (
        "facts",
        "Which availability or eligibility questions should always wait for you?",
        "到岗时间、资格等事项中，哪些必须留给你确认？",
    ),
    (
        "tracker",
        "Where will you check progress? Local, Notion, notes or another destination?",
        "想在哪里看进度？本地、Notion、备忘录或其他位置？",
    ),
    (
        "destination",
        "Which specific database, note or private folder? No secrets or private links.",
        "具体哪个数据库、笔记或私有目录？只填名称或路径，不填凭据和私人链接。",
    ),
    (
        "mailbox",
        "Which mailbox label should be verified, if any? No credentials.",
        "如需邮件功能，用哪个邮箱标识核对发件账号？不填密码。",
    ),
    (
        "schedule",
        "Preferred run times, batch limit, reminder channel and quiet hours?",
        "希望何时运行、每轮多少条、在哪里提醒、何时静默？",
    ),
]


def workspace():
    folder = Path(
        os.environ.get("APPLY_LOGBOOK_HOME") or Path.home() / ".apply-logbook"
    )
    folder = folder.expanduser().resolve()
    if folder == ROOT or ROOT in folder.parents:
        raise ValueError("Choose a private APPLY_LOGBOOK_HOME outside the repository.")
    return folder


def zone(name):
    if name == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        raise ValueError(
            "Unknown time zone. Check the IANA name or install tzdata."
        ) from None


def atomic(path, contents):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=path.parent, delete=False
    ) as f:
        f.write(contents)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def init(home, lang, tz, quick):
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    cfg = home / "settings.json"
    if cfg.exists() or (home / "jobs.db").exists():
        raise ValueError("Already initialized. Edit settings.json privately.")
    zh = lang == "zh"
    if not quick:
        print(
            "回车可跳过。不要填写密码、令牌或证件号。"
            if zh
            else "Enter skips a question. Never enter passwords, tokens or identity numbers."
        )
        if not tz:
            tz = input(
                "时区（IANA，默认 UTC） " if zh else "IANA time zone [UTC] "
            ).strip()
    tz = tz or "UTC"
    zone(tz)
    conf = {
        "language": lang,
        "timezone": tz,
        "mode": "research",
        "mail": "off",
        "schedule_enabled": False,
        "tracker": "local",
    }
    for k, en, cn in QUESTIONS:
        val = "" if quick else input((cn if zh else en) + " ").strip()
        conf[k] = val or conf.get(k, "")
    with cfg.open("x", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return conf


def settings(home):
    cfg = home / "settings.json"
    if not cfg.is_file():
        raise ValueError("Run init first or check APPLY_LOGBOOK_HOME.")
    conf = json.loads(cfg.read_text(encoding="utf-8"))
    if not isinstance(conf, dict) or conf.get("language") not in LABELS:
        raise ValueError("Choose en or zh in settings.json.")
    zone(conf.get("timezone") or "invalid")
    if not (home / "jobs.db").is_file():
        raise ValueError(
            "Missing jobs.db. Check your private folder before continuing."
        )
    return conf


def connect(home):
    db = sqlite3.connect(home / "jobs.db", timeout=10)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys = ON;
    CREATE TABLE IF NOT EXISTS jobs(k TEXT PRIMARY KEY, body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS tasks(k TEXT REFERENCES jobs, t TEXT, body TEXT NOT NULL,
        PRIMARY KEY(k,t));
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, k TEXT, stamp TEXT, body TEXT);
    CREATE TABLE IF NOT EXISTS delivered(token TEXT PRIMARY KEY, stamp TEXT);
    CREATE TABLE IF NOT EXISTS mirrors(dest TEXT, k TEXT, page TEXT, checksum TEXT,
        PRIMARY KEY(dest,k));
    """)
    return db


def as_day(s):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        raise ValueError("Use YYYY-MM-DD.")
    return date.fromisoformat(s)


def when(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Use a date or timestamp with UTC offset.")
    return dt


def check_key(s):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", s):
        raise ValueError("Keys use lowercase a-z, 0-9, hyphens or underscores.")
    return s


def valid_url(url):
    if not url:
        return
    p = urlsplit(url)
    if (
        p.scheme != "https"
        or not p.hostname
        or p.username is not None
        or re.search(
            r"[\s\\<>]|(?:signature|token|secret|session|password|auth|access_key|code)=",
            url,
            re.IGNORECASE,
        )
    ):
        raise ValueError(
            "Use a clean public HTTPS job URL without credentials or access links."
        )


def norm(s):
    return " ".join(s.casefold().split())


def all_jobs(db):
    return {
        r["k"]: json.loads(r["body"])
        for r in db.execute("SELECT * FROM jobs ORDER BY k")
    }


def stamp(now):
    return now.isoformat(timespec="seconds")


def record(db, key, patch, now):
    check_key(key)
    if set(patch) - set(FIELDS):
        raise ValueError("Unrecognized field.")
    patch = {k: v.strip() for k, v in patch.items() if v is not None}
    rows = all_jobs(db)
    old = rows.get(key)
    j = {
        **dict.fromkeys(FIELDS, ""),
        "stage": "lead",
        "reply": "unknown",
        "share": "no",
        **(old or {}),
        **patch,
    }
    if not j["company"] or not j["role"]:
        raise ValueError("A new record needs --company and --role.")
    if (
        j["stage"] not in STAGES
        or j["reply"] not in REPLIES
        or j["share"] not in ("yes", "no")
    ):
        raise ValueError("Check stage, reply and share.")
    if old and any(
        old[f] and norm(old[f]) != norm(j[f]) for f in ("company", "ref", "applied")
    ):
        raise ValueError(
            "Existing employer, reference and application date cannot be overwritten."
        )
    if old and old["stage"] in ENDED and j["stage"] != old["stage"]:
        raise ValueError("Closed record. Verify whether this is a new requisition.")
    if j["applied"] and as_day(j["applied"]) > now.date():
        raise ValueError("Application date is in the future.")
    if j["appointment"]:
        when(j["appointment"])
    if j["stage"] in {"lead", "prepared", "blocked"} and j["applied"]:
        raise ValueError("Do not mark an unsent record as applied.")
    if (
        j["stage"]
        in {
            "sent",
            "submitted",
            "review",
            "assessment",
            "interview",
            "offer",
            "rejected",
            "withdrawn",
        }
        and not j["applied"]
    ):
        raise ValueError("Specify the original --applied date.")
    changed = any(j[f] != (old or {}).get(f) for f in ("stage", "reply", "appointment"))
    if (
        changed
        and (
            j["stage"] not in {"lead", "prepared", "blocked"}
            or j["reply"] != "unknown"
            or j["appointment"]
        )
        and not patch.get("evidence")
    ):
        raise ValueError(
            "Provide --evidence for the new status or message. Use a short private pointer."
        )
    if old and old["evidence"] and not j["evidence"]:
        raise ValueError("Keep a reference to the evidence.")
    valid_url(j["url"])
    for other, v in rows.items():
        if other == key or norm(v["company"]) != norm(j["company"]):
            continue
        if v["ref"] and j["ref"] and norm(v["ref"]) != norm(j["ref"]):
            continue
        if (
            (j["ref"] and norm(v["ref"]) == norm(j["ref"]))
            or norm(v["role"]) == norm(j["role"])
            or (j["url"] and j["url"] == v["url"])
        ):
            raise ValueError(
                f"Possible duplicate of {other}. Reuse the key or verify both job IDs."
            )
    if old == j:
        return
    if not old or any(
        old[f] != j[f] for f in ("stage", "reply", "appointment", "evidence")
    ):
        j["event"] = stamp(now)
    body = json.dumps(j, ensure_ascii=False)
    db.execute(
        "INSERT INTO jobs VALUES(?,?) ON CONFLICT(k) DO UPDATE SET body=excluded.body",
        (key, body),
    )
    db.execute(
        "INSERT INTO events(k,stamp,body) VALUES(?,?,?)", (key, stamp(now), body)
    )


def task(db, key, tid, label, due, now, done=False):
    check_key(tid)
    job = all_jobs(db).get(key)
    if not job:
        raise ValueError("Unknown job key.")
    old = db.execute("SELECT body FROM tasks WHERE k=? AND t=?", (key, tid)).fetchone()
    prev = json.loads(old[0]) if old else None
    if done:
        if prev is None:
            raise ValueError("Unknown task.")
        obj = {**prev, "done": True}
    else:
        if job["stage"] in ENDED or not label.strip():
            raise ValueError("Use an active record and a short action label.")
        if due:
            as_day(due) if len(due) == 10 else when(due)
        if (
            prev
            and not prev["done"]
            and (label.strip(), due) == (prev["label"], prev["due"])
        ):
            return
        obj = {
            "label": label.strip(),
            "due": due,
            "done": False,
            "found": stamp(now),
            "revision": (prev or {}).get("revision", 0) + 1,
        }
    if obj == prev:
        return
    body = json.dumps(obj, ensure_ascii=False)
    db.execute("INSERT OR REPLACE INTO tasks VALUES(?,?,?)", (key, tid, body))
    db.execute(
        "INSERT INTO events(k,stamp,body) VALUES(?,?,?)",
        (key, stamp(now), json.dumps({"task": tid, **obj}, ensure_ascii=False)),
    )


def phase(due, now, found):
    if not due:
        age = (now.date() - when(found).astimezone(now.tzinfo).date()).days
        return ("unknown" if not age else "check-date-" + str(age), float("inf"), "")
    if len(due) == 10:
        days = (as_day(due) - now.date()).days
        p = (
            "overdue"
            if days < 0
            else "today"
            if not days
            else "tomorrow"
            if days == 1
            else "3d"
            if days <= 3
            else "new"
        )
        return (
            p,
            datetime.combine(as_day(due), datetime.min.time(), now.tzinfo).timestamp(),
            due,
        )
    dt = when(due).astimezone(now.tzinfo)
    hours = (dt.timestamp() - now.timestamp()) / 3600
    p = (
        next((f"{h}h" for h in (6, 24, 72) if hours <= h), "new")
        if hours > 0
        else "overdue"
    )
    return p, dt.timestamp(), dt.date().isoformat()


def token(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:20]


def snapshot(db, now):
    jobs = all_jobs(db)
    seen = {r[0] for r in db.execute("SELECT token FROM delivered")}
    alerts, todo = {}, {}
    for r in db.execute("SELECT * FROM tasks"):
        t, k = json.loads(r["body"]), r["k"]
        if t["done"] or jobs[k]["stage"] in ENDED:
            continue
        p, order, day = phase(t["due"], now, t["found"])
        todo.setdefault(k, []).append((order, day, t["label"]))
        sig = token([k, r["t"], t["revision"], t["due"], p])
        alerts[sig] = [k, r["t"], p, t["due"] or "?", t["label"]]
    result = {}
    for k, j in sorted(jobs.items(), key=lambda pair: pair[1]["applied"], reverse=True):
        items = sorted(todo.get(k, []))
        step = " / ".join(a[2] for a in items) or j["next"]
        if j["stage"] in ENDED:
            step = ""
        result[k] = [
            k,
            j["company"],
            j["role"],
            j["stage"],
            j["applied"],
            j["reply"],
            items[0][1] if items else "",
            step,
            j["url"],
            j["search"],
            j["summary"],
        ]
        if j["stage"] in {
            "interview",
            "assessment",
            "offer",
            "rejected",
            "withdrawn",
            "closed",
        } or j["reply"] in {"human", "decision"}:
            sig = token(
                [k, j["stage"], j["reply"], j["appointment"], j["evidence"], j["event"]]
            )
            alerts[sig] = [k, "update", j["stage"], j["reply"], j["appointment"], step]
    return result, {s: v for s, v in alerts.items() if s not in seen}


def acknowledge(db, tokens, now):
    pending = snapshot(db, now)[1]
    if set(tokens) - set(pending):
        raise ValueError("Stale or unknown receipt. Run check again.")
    db.executemany(
        "INSERT INTO delivered VALUES(?,?)", [(s, stamp(now)) for s in set(tokens)]
    )


def sheet_safe(v):
    v = " ".join(v.split())
    return "'" + v if v.startswith(("=", "+", "-", "@")) else v


def md(v):
    return (
        html.escape(" ".join(v.split()), quote=False)
        .replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def export(home, data, lang):
    labels = LABELS[lang]
    pretty = []
    for row in data.values():
        r = row.copy()
        if lang == "zh":
            for pos in (3, 5):
                r[pos] = ZH[r[pos]]
        pretty.append(r)
    out = io.StringIO(newline="")
    csv.writer(out).writerows([labels] + [[sheet_safe(v) for v in r] for r in pretty])
    atomic(home / "applications.csv", "\ufeff" + out.getvalue())
    lines = [
        "# ApplyLogbook",
        "",
        "| " + " | ".join(labels) + " |",
        "|" + "---|" * len(labels),
    ]
    lines.extend("| " + " | ".join(map(md, r)) + " |" for r in pretty)
    atomic(home / "applications.md", "\n".join(lines) + "\n")
    # Local dashboard. Job pages are links, never embedded remote content.
    esc = html.escape
    zh = lang == "zh"
    search = (
        "搜索公司、职位、邮件关键词或摘要"
        if zh
        else "Search company, role, email keyword or summary"
    )
    heading = "求职进度" if zh else "Applications"
    all_stages = "全部进度" if zh else "All stages"
    link_text = "职位链接 ↗" if zh else "Posting ↗"
    stages = sorted({r[3] for r in pretty})
    options = "".join("<option>" + esc(s) + "</option>" for s in stages)
    rows = []
    for r in pretty:
        k, company, role, stage, day, reply, due, step, url, term, summary = map(esc, r)
        link = (
            f'<a rel="noreferrer noopener" target="_blank" href="{url}">{link_text}</a>'
            if url
            else ""
        )
        rows.append(f"""<tr data-stage="{stage}"><td><details><summary><b>{company}</b><br>{role}</summary>
        <p>{summary}</p>{link}<p>{labels[9]} <code>{term}</code></p><small>{k}</small></details></td>
        <td><span>{stage}</span></td><td>{day}</td><td>{reply}</td><td><strong>{due}</strong></td><td>{step}</td></tr>""")
    titles = "".join(
        "<th>" + v + "</th>" for v in [labels[1] + " / " + labels[2], *labels[3:8]]
    )
    page = f"""<!doctype html><html lang="{lang}"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>ApplyLogbook · {heading}</title><style>
body{{font:16px/1.55 system-ui,sans-serif;background:#f5f7f6;color:#182c34;margin:5vw auto;padding:0 4vw;max-width:1320px}}
header,nav{{display:flex;gap:16px;align-items:center;flex-wrap:wrap}}header{{justify-content:space-between}}
h1{{font-size:2.1em;margin:.4em 0}}small,code,summary,p{{overflow-wrap:anywhere}}small,a{{color:#006456}}
b{{font-size:1.04em}}input,select{{padding:11px 14px;font:inherit;border:1px solid #cad9d5;background:white;border-radius:8px;min-width:0}}
input{{flex:1 1 340px}}section{{overflow:auto;margin-top:24px;background:white;border:1px solid #d9e3de;border-radius:10px}}
table{{border-collapse:collapse;width:100%;min-width:810px;text-align:left}}th,td{{padding:15px 14px;vertical-align:top;overflow-wrap:anywhere}}
td:first-child{{width:32%}}td:nth-child(3),td:nth-child(5){{white-space:nowrap}}th{{background:#153d40;color:white}}td{{border-bottom:1px solid #e0e7e5}}
summary{{cursor:pointer}}summary::marker{{color:#00816a}}span{{background:#def4e8;color:#105647;border-radius:5px;padding:3px 7px}}
strong{{color:#9f4114}}code{{user-select:all}}tr:hover{{background:#f4fbfa}}
</style><header><h1>{heading}</h1><small>ApplyLogbook / <output id="count">{len(rows)}</output></small></header>
<nav><input type="search" aria-label="{search}" placeholder="{search}"><select aria-label="{all_stages}"><option value="">{all_stages}</option>{options}</select></nav>
<section><table><thead><tr>{titles}</tr></thead><tbody>{"".join(rows)}</tbody></table></section>
<script>
const q=document.querySelector("input"), s=document.querySelector("select");
function filter() {{
 let n=0;
 for(const row of document.querySelectorAll("tbody tr")) {{
   row.hidden=!!((s.value && s.value!==row.dataset.stage)||!row.textContent.toLowerCase().includes(q.value.trim().toLowerCase()));
   if(!row.hidden) n++;
 }}
 document.querySelector("output").textContent=n;
}}
q.oninput=filter; s.onchange=filter;
</script></html>"""
    atomic(home / "index.html", page)


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for op in ("init", "demo"):
        a = sub.add_parser(op)
        a.add_argument("--lang", choices=["en", "zh"], default="en")
        if op == "init":
            a.add_argument("--zone", help="IANA zone, defaults to UTC")
            a.add_argument(
                "--quick", action="store_true", help="Skip prompts, keep safe defaults"
            )
    a = sub.add_parser("record")
    a.add_argument("key")
    for f in FIELDS:
        choices = {"stage": STAGES, "reply": REPLIES, "share": ["no", "yes"]}.get(f)
        a.add_argument("--" + f, choices=choices)
    a = sub.add_parser("task")
    a.add_argument("key")
    a.add_argument("id")
    a.add_argument("label")
    a.add_argument("--due", default="", help="YYYY-MM-DD or ISO timestamp with offset")
    a = sub.add_parser("done")
    a.add_argument("key")
    a.add_argument("id")
    a = sub.add_parser("history")
    a.add_argument("key")
    sub.add_parser("doctor")
    sub.add_parser("check")
    a = sub.add_parser("ack")
    a.add_argument("tokens", nargs="+")
    return p


def example(db, now, lang="en"):
    zh = lang == "zh"
    record(
        db,
        "demo-1",
        {
            "company": "示例工作室" if zh else "Example Studio",
            "role": "研究助理" if zh else "Research assistant",
            "stage": "interview",
            "reply": "human",
            "applied": str(now.date()),
            "evidence": "Example invitation",
            "url": "https://example.org/jobs/101",
            "summary": "核对研究数据，记录质量问题。"
            if zh
            else "Check data quality in a research project.",
            "search": '"示例工作室" AND "研究助理"'
            if zh
            else '"Example Studio" AND "Research assistant"',
        },
        now,
    )
    task(
        db,
        "demo-1",
        "rsvp",
        "回复面试邀请" if zh else "Reply to invitation",
        stamp(now + timedelta(hours=5)),
        now,
    )
    record(
        db,
        "demo-2",
        {
            "company": "示例公司" if zh else "Sample Works",
            "role": "分析员" if zh else "Analyst",
            "stage": "prepared",
            "next": "检查动机信" if zh else "Review cover letter",
        },
        now,
    )


def run(args):
    demo = args.cmd == "demo"
    home = Path(tempfile.mkdtemp(prefix="apply-logbook-demo-")) if demo else workspace()
    if demo or args.cmd == "init":
        cfg = init(home, args.lang, "UTC" if demo else args.zone, demo or args.quick)
    else:
        cfg = settings(home)
    now = datetime.now(zone(cfg["timezone"]))
    with closing(connect(home)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if demo:
            example(db, now, cfg["language"])
        elif args.cmd == "record":
            record(db, args.key, {k: getattr(args, k) for k in FIELDS}, now)
        elif args.cmd == "task":
            task(db, args.key, args.id, args.label, args.due, now)
        elif args.cmd == "done":
            task(db, args.key, args.id, "", "", now, done=True)
        elif args.cmd == "history":
            for r in db.execute(
                "SELECT stamp,body FROM events WHERE k=? ORDER BY id", (args.key,)
            ):
                print(*r)
            return
        elif args.cmd == "ack":
            acknowledge(db, args.tokens, now)
        elif args.cmd == "doctor":
            print(
                "Python",
                sys.version.split()[0],
                "| SQLite",
                db.execute("PRAGMA quick_check").fetchone()[0],
            )
            print(
                "Zone",
                cfg["timezone"],
                "| Lang",
                cfg["language"],
                "| Private directory",
                home,
            )
            print("Local only. Check host connectors, sender and scheduler separately.")
        data, alerts = snapshot(db, now)
        export(home, data, cfg["language"])
        print(
            "DEMO · " if demo else "",
            len(data),
            "记录" if cfg["language"] == "zh" else "records",
            "|",
            home / "index.html",
        )
        for receipt, parts in alerts.items():
            print("ALERT", receipt, *data[parts[0]][1:3], *parts, sep="\t")
        if not alerts:
            print(
                "待提醒 0" if cfg["language"] == "zh" else "No unacknowledged alerts."
            )


if __name__ == "__main__":
    os.umask(0o077)
    try:
        run(parser().parse_args())
    except (ValueError, OSError, sqlite3.Error, EOFError) as exc:
        sys.exit(f"ApplyLogbook: {exc}")
