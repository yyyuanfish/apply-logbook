# ApplyLogbook

[简体中文](README.zh-CN.md) · [Setup and troubleshooting](references/guide.md) · [Agent instructions](SKILL.md) · [MIT](LICENSE)

A job search skill and a small local tracker. Open one record to see what you applied for, which email to look up, whether a person replied and what you need to do next.

| Company / role | Stage | Reply | Deadline | Next step |
| --- | --- | --- | --- | --- |
| Example Studio · Research assistant | Interview | Human | May 8 | Confirm availability |
| Sample Works · Analyst | Prepared | Unknown | — | Review cover letter |

*Fictional examples.* A receipt and an interview request have different meanings. The tracker keeps stage and reply separate.

## Try it in a minute

**With an AI assistant** give it this repository or the files listed below, then paste this request.

> Read SKILL.md and references/guide.md. Tell me which tools you actually have. Ask the setup questions together, let me skip items and show a fictional trial. Start locally. Do not apply, connect accounts, send mail, write to external services or schedule anything yet.

**With a terminal** download and extract the ZIP, or use **Code → HTTPS** and clone the address you copied. Open a terminal inside the folder containing `SKILL.md`. Run with Python 3.10 or newer. Use `python3` on macOS/Linux or `py -3.10` on Windows if appropriate.

```sh
python scripts/logbook.py demo
```

Open the printed `index.html` path in a browser. Expand a company, search a keyword or filter the stage. The demo writes two fictional applications to a fresh temporary folder. It does not touch your real tracker. The local workflow uses the Python standard library. On systems without a time-zone database, install `tzdata` to use named zones.

```sh
python scripts/logbook.py init
python scripts/logbook.py doctor
python scripts/logbook.py check
```

The wizard stores your answers in a private settings file outside the checkout. Opening the tracker or installing the skill does not start a background service. [Walk through a complete application and reply](references/guide.md#walkthrough).

## Pick a host

| Environment | How to start |
| --- | --- |
| [Codex](https://developers.openai.com/codex/skills/) | Open the clone and ask the agent to read `AGENTS.md` and `SKILL.md`. In a compatible skill directory, invoke `$apply-logbook`. |
| [Claude Code](https://code.claude.com/docs/en/skills) | Copy the package to `~/.claude/skills/apply-logbook/` and invoke `/apply-logbook`. |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) or [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) | On supported versions put the folder in `.agents/skills/apply-logbook/` in the project. Check the host's skill list. |
| Other file-reading agents | Point them at `SKILL.md`, this README and the guide. Ask them to run the local commands if supported. |
| Chat-only AI | Paste the instructions, the relevant guide section and redacted inputs. Ask for a table or draft. Save it yourself and supply it next time. |
| No AI | The CLI can record events, generate reports, calculate reminders and optionally mirror reviewed rows to Notion. |

Keep `SKILL.md` directly inside the `apply-logbook` directory, with `scripts/` and `references/` next to it. Avoid nesting the extracted archive twice. This package uses the [Agent Skills format](https://agentskills.io/specification). Different hosts provide different tools. A model that only generates text cannot independently operate your browser, mailbox or scheduler.

<a id="setup"></a>
## What you will be asked

| Question | Example answer |
| --- | --- |
| Which roles, locations, work arrangements and exclusions? | “Compare analyst roles. Ask me about location.” |
| Which sources? | “Employer sites and postings I paste.” |
| Which templates, languages and formatting limits? | “Use my private CV folder. Follow each posting.” |
| Which eligibility or availability answers need review? | “Leave unresolved questions for me.” |
| Where should progress appear? | “Local dashboard first, then Notion.” |
| Which exact destination? | “My private Applications database.” Identify the database, note or folder before writing. |
| Which mail account should the agent verify? | “Work Outlook. Start with drafts only.” |
| What cadence, limit, quiet hours and notification channel? | “Weekday review, at most two drafts, notify in private chat.” |

Set your time zone as well. A blank means unknown. No identity document numbers, passwords or access tokens belong in these answers. The agent should ask separately before enabling external writes. A permission to read mail does not authorize sending.

## Workflow

```mermaid
flowchart TD
  A[Private setup and dry run] --> B[Check existing applications and replies]
  B --> C[Screen new listings and remove duplicates]
  C --> D[Match CV and letter to the actual job]
  D --> E{Ready and authorized?}
  E -->|No| F[Keep a draft and list the blocker]
  E -->|Yes| G[Submit and verify evidence]
  F --> H[Update the same record]
  G --> H
  H --> I[Local reports and optional external tracker]
  I --> J[Review replies, interviews and deadlines]
  J --> K[Notify once per change or reminder window]
  K -->|Next approved run| B
```

## Where to see progress

- **Local** · Open `~/.apply-logbook/index.html` after `check`. The same folder contains `applications.csv` and `applications.md`. Copy the path from `doctor` if you changed the data directory.
- **Notion** · Open the database you chose at setup. Keep stage, reply, deadline and next step in the table. Open a company to see the job link, search terms and summary. Use a connected agent or the optional [Notion adapter](references/guide.md#notion).
- **Notes or other tools** · Read the Markdown file in a private notes folder, import CSV, or authorize the host to update a single existing note or sheet. [Other destinations](references/guide.md#other).
- **Outlook and calendar** · Decide whether the assistant can read, draft or send. Replies get classified after a connected assistant checks them or you record them. [Account setup and safeguards](references/guide.md#outlook).
- **Reminders** · Configure the host or OS scheduler separately. Review invitations, reschedules, missing files and tests, including deadlines without a precise time. [Schedule and stop a run](references/guide.md#schedule).

**Default privacy** · No user account, preferred country, employer list, work eligibility, CV or real application history ships with the package. SQLite and reports stay on your device by default. They are ordinary local files. Protect the folder and review what your AI provider can access.

## What changed from ApplyPilot

Based on [ApplyPilot by Yvonne He](https://github.com/yvonnehe772/applypilot) at [the source revision](https://github.com/yvonnehe772/applypilot/tree/1e84f9d6916afdbe41e74ec5247e5ea4929db925), under the [MIT license](LICENSE). This is an independent adaptation.

The original onboarding, screening, résumé routing, approval and evidence principles remain. This edition adds an offline event ledger and searchable reports, separate reply tracking, a Notion mirror with read-back checks, reminder receipts, bilingual setup and scheduling instructions. The playbook also covers human-submitted applications, changing application languages, uploaded letters, mailbox identity, duplicate outreach, changed interview times and recovery after a timeout.

[Debug a setup](references/guide.md#debug) · [Read the Chinese guide](references/guide.zh-CN.md)
