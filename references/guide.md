# ApplyLogbook field guide

[English home](../README.md) · [中文指南](guide.zh-CN.md) · [Practice](#walkthrough) · [Outlook](#outlook) · [Notion](#notion) · [Notes](#other) · [Scheduling](#schedule) · [Debugging](#debug)

## 1. Choose a boundary before connecting accounts

Start with `demo`. Keep **one workspace for one person**. Use a local device or an approved private environment. The CLI never scans your home directory for a CV. Give the assistant only the files and folders needed. Keep a private copy of your verified facts, application rules, template choices and approved responses. A profile, a job ad and an email are data. Only the user can grant authority.

| Mode | Allowed work |
| --- | --- |
| Research | Find public openings, compare requirements, record leads. Default. |
| Prepare | Create tailored materials and drafts with authorized tools. Stop before sending, submitting or exposing information to a portal without permission. |
| Reviewed application | Show the employer, URL, fields, documents and intended action. Proceed within the user's specific authorization and the host's rules. |
| Scheduled | Specify sources, scope, limits, actions, destination, reminder channel and stop conditions. Without explicit scope, restrict the run to checking local reminders. |

First run the wizard from the repository root. Omit `--quick` for questions. Use `--lang zh` for Chinese.

```sh
python scripts/logbook.py init --quick --zone UTC
python scripts/logbook.py doctor
```

- Defaults live in `~/.apply-logbook/`. Set the environment variable `APPLY_LOGBOOK_HOME` to an absolute private directory **before** init to change it. Use the same location in every run. Never use the repo, a public folder or a shared sync drive for the private store.
- `settings.json` records preferences. The host reads it and obtains separate permissions. Values such as `schedule_enabled`, `mode` and `mail` are guidance for a host. Editing them cannot create a schedule or grant account access. `language` and `timezone` affect the local reports. Keep these stable after connecting a mirror.
- `jobs.db` holds events, receipts and task history. The generated dashboard, Markdown and CSV are disposable views. Do not edit those files as a source. Back up the folder privately while tools are stopped. It is not encrypted by this package.
- If a host cannot read a local folder, use a private workspace it can access or copy a redacted table between sessions. Never upload the whole private directory as a skill.

<a id="walkthrough"></a>
## 2. Follow one fictional application

For a clean rehearsal use a separate empty workspace. Replace all example values before real use. All commands below run from the package root.

```sh
python scripts/logbook.py record studio-101 --company "Example Studio" --role "Analyst" --ref R101 --url https://example.org/jobs/101 --search "Example Studio R101" --summary "Evaluate reports and document data quality." --next "Review the posting"
python scripts/logbook.py record studio-101 --stage prepared --next "Review the final PDF"
python scripts/logbook.py check
```

Match the employer and posting reference first. Use a short stable key per opening. Use separate references for two openings with the same title. Confirm manual applications using the user's receipts. Verify the original application date. If that date is unclear, record a private lead with a verification note and withhold it from application totals.

**Materials checklist**

1. Save the posting source, employer, reference, location, contract and language privately. Use explicit language and file instructions first. Choose a matching CV template and adjust the order and depth of verified evidence. Ask only for facts that affect the application.
2. Write a brief letter around one job responsibility and one real contribution. Preserve team attribution. A page count is a user or employer decision. Review every rendered page, links and file names. Never invent achievements or employment dates.
3. Optional checks need Poppler's `pdfinfo` and `pdftotext` on PATH. For a local draft with exactly one CV and one letter, run the following with your own file paths. Omit options you do not need. The script compares actual attachment bytes and flags unexpected recipients or attachments. It does not verify consent, facts or live portal uploads.

```sh
python scripts/check_materials.py CV.pdf --pages 2 --letter Letter.pdf --draft Review.eml --sender candidate@example.invalid --recipient hiring@example.invalid
```

4. When authorized, upload the right files, including a tailored letter wherever the portal accepts one. Reopen the form, check every required field and displayed file name, and record whether the draft is local, currently visible or saved by the portal. Recheck after interruptions. Never count a click or a spinner as success.
5. Keep unconfirmed applications and blockers separate from confirmed applications. On a timeout, check the portal and inbox first. Stop for CAPTCHAs, passwords, legal decisions, unknown eligibility, destructive actions and candidate-only tests.

**After a verified receipt or a new reply**, update the same key. The sample dates below are illustrative.

```sh
python scripts/logbook.py record studio-101 --stage submitted --applied 2025-04-02 --reply automatic --evidence "Portal receipt R101" --next "Wait for recruiting"
python scripts/logbook.py record studio-101 --stage interview --reply human --evidence "Invitation round 1" --appointment 2030-05-09T14:00:00+02:00 --next "Prepare examples"
python scripts/logbook.py task studio-101 rsvp "Confirm availability" --due 2030-05-08T16:00:00+02:00
python scripts/logbook.py check
python scripts/logbook.py history studio-101
```

| Input | Interpretation |
| --- | --- |
| `--stage` | `lead`, `prepared`, `blocked`, `sent`, `submitted`, `review`, `assessment`, `interview`, `offer`, `rejected`, `withdrawn` or `closed`. `sent` means a verified outgoing application without confirmed receipt. An offer does not mean it was accepted. |
| `--reply` | `unknown` if unchecked, `none` only after a successful check, `automatic` for an acknowledgement, `human` for substantive correspondence, `decision` for a result. Preserve the latest meaningful reply. |
| `--evidence` | A short private source pointer for a new stage, reply or appointment. Never copy the whole thread, private link or secret. Keep the same pointer on rechecks. |
| `--appointment` | Interview time with UTC offset, stored privately. Use `--appointment ""` to clear a cancelled time with updated evidence. |
| `task KEY TASK_ID LABEL` | Create or revise a task. Use a different ID for each action. Omit `--due` if unknown. Use only non-sensitive labels because they can appear on the tracker. |
| `done KEY TASK_ID` | Close the completed or cancelled task after verification. This is separate from acknowledging a notification. |

Check `index.html` after a run. Expand the company to find the link and mail query. Exact interview times and evidence are kept out of shared reports. While tasks are open, their labels replace the generic next step. The earliest known deadline appears in the table. Terminal decisions suppress open task reminders.

<a id="outlook"></a>
## 3. Connect Outlook, verify the sender and classify replies

**The Python scripts have no mailbox access.** The AI host needs an Outlook or Microsoft 365 connector, or a browser session that the user has authorized. If none is available, paste a redacted message and ask for a classification and draft. Follow the same process for other mail services.

1. In the host's apps or connections settings, choose the mail provider. Sign in through its own sign-in screen, choose the intended account, check the requested permissions and confirm what the host can actually do. Organization policy may require an administrator. Do not give the model your password, recovery code or token.
2. Start with a narrow read-only test. “Search this mailbox for the sample role I specify. Return only the stage, reply type and pending actions. Do not send, mark complete or RSVP.” Include read as well as unread correspondence. Check sent items, related threads, junk and calendar changes when authorized.
3. For drafts, try “Create one unsent draft for the verified hiring contact. Show From, To, language, subject and attachments. Stop before sending.” A plain text suggestion is the fallback if creating a draft is unsupported.
4. Grant sending separately. Example scope for one message: “Send only the reviewed draft for studio-101 from the selected mailbox to the verified recipient. Do not change attachments, respond to invitations or send another follow-up.” For a recurring workflow, specify recipients or a verifiable class, template constraints, cap, time window and expiry. Some hosts still require approval for each send.
5. Before sending, verify the live From identity, public recruiting source or original thread, recipients, subject, attachments and Sent history. Never guess an address or resend after an unclear result. Use the job language unless instructed otherwise. Mention one reason for interest and one relevant contribution. If the portal failed, ask where to apply. Only claim a successful application after verification.
6. Verify the item in Sent. Save timestamp, language, file names, recipient source and delivery evidence privately. Bounces require review. Update `--reply` based on actual messages. Distinguish a scheduling link from a booked meeting. For new or rescheduled interviews, assessments, signatures or missing documents, update the row, create the task and notify promptly. A calendar event and its email normally represent the same action.
7. To disconnect, stop the recurring task, disconnect the connector and revoke the app's permissions in the account if appropriate. Check existing drafts and scheduled mail separately.

For hosts using delegated Microsoft Graph, [message listing](https://learn.microsoft.com/en-us/graph/api/user-list-messages?view=graph-rest-1.0) can start with `Mail.ReadBasic` for metadata. Full content needs mail read access. [Draft creation](https://learn.microsoft.com/en-us/graph/api/user-post-messages?view=graph-rest-1.0) uses `Mail.ReadWrite`. [Sending](https://learn.microsoft.com/en-us/graph/api/user-sendmail?view=graph-rest-1.0) uses `Mail.Send`. A service accepting the request does not prove delivery. Calendar access is separate. Use only necessary permissions.

<a id="notion"></a>
## 4. Put everything in one Notion database

**Connector or browser route.** Open the chosen parent page and identify the exact database. Search the full data source, including hidden or paginated rows. If using an existing layout, map the fields by name. Use the database's New action and reopen the row. Never paste a second table into the surrounding page. On the main view show company, role, stage, applied date, reply, deadline, next step and link. Sort newest first. Hide long fields only in this view. Open a company to read the search terms and summary. Keep hand-written notes. Do not change sharing permissions.

**Optional direct API route.** Choose this or the connector as the writer, never both. Use a dedicated private database. The adapter is one-way. It does not provision a workspace or delete pages.

1. Run `python scripts/notion_sync.py --schema en`, or use `zh` for a Chinese workspace. Create the exact columns in one database. Set Company to the title type, both dates to Date, Job URL to URL and all other fields, including Key, to plain Text. Keep separate manual notes in the page body or other columns. Machine stage and reply codes stay in English in this adapter.
2. Create an integration through [Notion's setup guide](https://developers.notion.com/docs/create-a-notion-integration), limit access to the selected database and grant read, insert and update capabilities. Supply `NOTION_TOKEN` through a private secret manager and `NOTION_DATA_SOURCE` through the runtime environment. Get the [data source ID](https://developers.notion.com/guides/get-started/upgrade-guide-2025-09-03) for the actual table. A page URL or view ID is insufficient. The adapter uses API version `2025-09-03`.
3. Only mark rows approved for this destination. Check the summary, next action, public URL, role and search terms before sharing. Review updates before later syncs as well. The adapter excludes private evidence, appointment times and unsent records. Avoid names, email bodies, addresses and tracking parameters.
4. Run the preview, then a read-only remote check, then the authorized write. Verify the database and click the first column.

```sh
python scripts/logbook.py record studio-101 --share yes
python scripts/notion_sync.py
python scripts/notion_sync.py --check
python scripts/notion_sync.py --apply
```

No option performs a live write except `--apply`. The same opt-in controls file mirrors. Setting `--share no` stops future Notion updates for that record. It does not erase a previously shared page. A new file export omits the row. The adapter checks field types, duplicate keys, remote edits and read-back values. After a conflict, compare the local history and remote page before reconciling. Never clear a database to resolve a mismatch.

<a id="other"></a>
## 5. Use Markdown, CSV, a notes app or a sheet

Local reports always include all your records. For a **separate** private mirror of approved rows choose a new absolute path for a dedicated `.md` or `.csv` file. Replace the path below. Keep free-form notes in a different file.

```sh
python scripts/note_sync.py --to "/private-folder/Applications.md"
python scripts/note_sync.py --to "/private-folder/Applications.md" --apply
```

The first command previews. The second updates one file and verifies its bytes. A changed file stops synchronization. The destination must be outside the repository and the ledger directory. For a notes app without file access, authorize the host to locate a particular account, folder and note, then replace only a dedicated application table. For a sheet, choose one tab and use Key for matching. Read it back. CSV import alone is a snapshot. If no writer is available, keep the local file and report the pending sync.

<a id="schedule"></a>
## 6. Schedule a run and handle reminders

Record a time zone, frequency, maximum scope, permitted writes, quiet hours, alert channel and stop date. Ask an automation-capable host to create **two separate tasks**. Confirm that the scheduler shows the next run in the intended zone, has the same private workspace, and can send a test notification. Check for a previous schedule before creating another.

For automatic mirroring, include one destination in the task. Give the scheduled process the same private environment as your manual run. After recording changes, have it preview `python scripts/notion_sync.py`, run `python scripts/notion_sync.py --check` and only then run `python scripts/notion_sync.py --apply` within the approved scope. For a file, use the two `note_sync.py` commands above instead. A host can call its own authorized connector instead of either script. If read-back fails, retain the local record, report the sync failure and stop the write.

**Search and review prompt**

> Read SKILL.md, the private settings and the latest history. Check reminders and authorized correspondence first. Find up to the configured number of new suitable roles. Compare official postings and deduplicate. Stay within the approved action mode. Update the local ledger, verify approved mirrors, and check replies again. Report new confirmations, pending work, deadlines and failures separately. Do not submit or send without permission.

**Reminder-only prompt**

> Never apply, contact employers, take assessments or RSVP. Check the approved inbox, calendar and existing applications. Update the same role on meaningful changes. Run check. Immediately notify me privately of new human replies, interviews, deadlines or tasks. Give the role, action, local time, original offset when known, source hint and urgency. Record the receipt only after delivery. State clearly if a source was unavailable.

An OS scheduler can run the **local check only**. For example, a private cron job can call `0 * * * * /absolute/path/to/python /absolute/path/to/apply-logbook/scripts/logbook.py check`. On Windows Task Scheduler, choose the Python executable, specify the full script path in quotes followed by `check`, and run as the same user. Capture output privately. A separate host or notifier is required to deliver notifications. Avoid public CI logs. A sleeping device may miss a run.

- Check immediately after each new action. Check often enough to catch short deadlines. An hourly review is one possible setting. If a deadline falls before the next run, alert the user immediately.
- A timestamp with offset triggers the nearest applicable window on each check, from first discovery through 72, 24 and 6 hours to overdue. Date-only tasks use calendar days, including today. Tasks without a deadline prompt a daily recheck. No fake midnight deadline is displayed.
- Each alert has a receipt. After delivering an alert, run `python scripts/logbook.py ack RECEIPT` using the printed value. Batch receipts with spaces. Re-running an acknowledged window stays quiet. A changed deadline gets a new receipt. When the user finishes the task run `python scripts/logbook.py done studio-101 rsvp`. The agent must not acknowledge an unsent alert.
- Test with `demo` first. Disable or delete the schedule in the host or OS to stop it. Verify that there is no next run. Deleting the clone alone leaves scheduled commands behind.

<a id="debug"></a>
## 7. Debug and recover

| Symptom | What to check |
| --- | --- |
| Skill invisible | Verify the folder name, frontmatter and host skill discovery. Try reading `SKILL.md` directly. |
| Python or zone error | Check `python --version` for 3.10+. Install `tzdata` if needed. Try `--zone UTC` on a new test workspace. |
| Wrong or empty tracker | Run `doctor` and compare the account, directory, zone and `APPLY_LOGBOOK_HOME` with the scheduled environment. Do not initialize over another person's history. |
| No new replies | Verify connector scope, From identity and the search window. Inspect the actual thread. A failed read leaves the state unknown. |
| Notion 401, 403, 404 or missing properties | Confirm integration access, the exact data source and `--schema`. On a rate limit wait before a read-only check. After an ambiguous write, reconcile first. |
| Duplicate, changed or missing page | Inspect the full dataset and stable key. Preserve edits and resolve manually. Do not reapply. |
| Overdue or repetitive alert | Inspect `history KEY`, time zone, task ID, acknowledgements and reschedules. Acknowledging a notification leaves the task open. |
| Draft or form uncertain | Check the live portal and Sent folder. Distinguish a local file from an uploaded attachment. Never retry blindly. |
| Can't update a file | Close the spreadsheet, check permissions and rerun `check`. Keep manual notes separate from generated files. |

Run `python -m unittest discover -s tests -v` for offline tests. The Notion tests use a fake service. They cannot prove real account permissions. For a safe bug report, reproduce with fictional data, include OS, Python version and a redacted error. Never share the private database, personal URLs, real documents, mail, logs, tokens or screenshots.
