# CRM Pipeline Tracker 🗂️

CRM is a private, local-first CLI that keeps a freelance pipeline honest — from the first application through proposals, contracts, invoices, and getting paid. I built it because a spreadsheet doesn't remind you to follow up, and a SaaS CRM won't run offline on a laptop with no network. It's built on **DuckDB** for the single-file database, **Typer** + **Rich** for the console UX, and **fpdf2** to generate the proposal/contract/invoice PDFs. Everything lives in one project folder — nothing syncs anywhere, and no credentials ever leave your machine.

- The short version of how it works, one document flow:
  - every job is a numbered folder on disk plus a row in DuckDB (`add` creates both); proposals, contracts, and invoices drop in as PDFs in that folder.
  - a job is never just a status field — a `job_events` log records the whole lifecycle, and `show <id>` prints it as a timeline.

Why lean on a local DB at all instead of a spreadsheet? A spreadsheet is fine until the second client overlaps the first — then you forget which one you invoiced, miss a follow-up date, or pay a proposal you never sent. A baseline of structure (a jobs table, a payments ledger, a due-date schedule) removes the forgetting: `crm ls` is today's todo, `crm invoices --status overdue` is your nag, and the event log means "paid but I forgot to flip the status" can't happen — status is _derived_, never stamped.

---

## Contents

1. [Core Philosophy: Your Computer Is the Source of Truth](#core-philosophy-your-computer-is-the-source-of-truth)
2. [Key Features](#key-features)
3. [System Architecture](#system-architecture)
4. [Getting Started](#getting-started)
5. [Job Status Flow](#job-status-flow)
6. [Usage](#usage)
   i. Add a job
   ii. Move a job through the flow
   iii. Invoices: documents, schedules, and a payments ledger
   iv. Record a payment
   v. The timeline view
   vi. Meetings
   vii. Client profiles
7. [Deferred — built storage, no UI yet](#deferred--built-storage-no-ui-yet)

---

## Core Philosophy: Your Computer Is the Source of Truth

Most freelance tools want you to log into a web app and let it sync to someone's server. CRM doesn't work that way — it never touches a login, and it doesn't need one. The whole flow looks like this:

- Add a job locally (`crm add`) — it makes a folder, a JSON capture, and a DB row
- Generate the proposal, contract, and invoice PDFs as the deal moves
- Record payments against an invoice's ledger when they come in
- The PDFs and the DB live in the project folder — nothing gets uploaded anywhere

The only thing that ever leaves the folder is whatever you attach to an email yourself — never the ledger, never the DB.

> **Where your data lives:**
> `data/crm.db` (the DuckDB file), `jobs/<NNN>_<client>/` (per-job folders + PDFs), and `logs/crm.log`. All three are gitignored out of the box, so a database reset or a test run never ends up in a commit by accident.

---

## Key Features

- **Job-centric numbering.** Every job is `#N` (from an in-DB sequence), with a matching `jobs/00N_client/` folder. No remembering "invoice 47" — you track the job, its billing follows.
- **Lifecycle event log.** Every status change appends a row to `job_events` with a timestamp and any generated PDF path. `crm show <id>` renders it as a timeline, so the history can't drift from the current status.
- **Invoices as living documents, not rows.** An invoice is one billing document with a `invoice_schedule` (what's due, when) and a `invoice_payments` ledger (what's been received). Installments are a 3-row schedule; full payment is a 1-row schedule — same machine.
- **Status derived, never stamped.** SENT / PARTIAL / OVERDUE / PAID are computed from the schedule + ledger, not stored columns. The "got paid but forgot to flip the status" failure mode physically can't happen — there's nothing to remember.
- **Installment billing.** `crm invoice 1 '$1,200' --installments 3` splits the total and spreads due dates monthly, clamping the anchor day to month end (the 31st in Feb becomes the 28th/29th).
- **Human date parsing.** Type dates the way you write them — `9/1/24`, `9-1-24`, `2024-09-01` all parse. No more DuckDB quietly reading `9` as the year and storing `0009-01-24`.
- **Generated PDFs.** Proposals, contracts, and invoices write to the job's folder at each milestone; the event log records the path so `show` can surface it.
- **Schema-migration guard.** A `SCHEMA_VERSION` bump backs up `crm.db` to `crm.db.bak` and recreates the schema, rather than `CREATE TABLE IF NOT EXISTS` silently keeping a stale layout after a reset.
- **Overdue detection.** `crm invoices --status overdue` finds any invoice with a schedule line past its due date and a short ledger.
- **Client profiles with same-name disambiguation.** Two clients named "Jane Doe" from different cities are distinct users with full address/contact info — invoice PDFs render the correct To: block, and `crm ls` shows the city to tell them apart.

---

## System Architecture

```
├── data/                    # runtime data (gitignored)
│   └── crm.db               # DuckDB database (jobs + invoices + events)
├── jobs/                    # auto-created per-job folders (gitignored)
│   └── 001_acme/
│       ├── info.json        # raw JSON capture of the job
│       ├── proposal.pdf
│       ├── contract.pdf
│       └── invoice_1.pdf
├── logs/                    # log output (gitignored)
│   └── crm.log
├── tests/                   # pytest suite (conftest auto-isolates each test)
├── pyproject.toml
└── src/crm/
    ├── __main__.py          # enables `python -m crm`
    ├── cli.py               # Typer app + command wiring
    ├── config.py            # paths, constants (SCHEMA_VERSION, INVOICE_DUE_DAYS)
    ├── db.py                # get_db() + SCHEMA_SQL + migration guard
    ├── models.py            # Job/Invoice/User dataclasses + status enums
    ├── utils.py             # clean_amount, parse_date, split_amount, spread_due_dates
    ├── commands/            # thin Typer wrappers (jobs, invoices, show, meeting, user)
    ├── services/            # business logic (jobs, invoices, events, meetings, users)
    └── pdf/                 # PDF builders (base, contracts, invoices, proposals)
```

---

## Getting Started

```bash
uv sync                       # install the package + dependencies into .venv

# Run via the `crm` console script:
uv run crm --help

# ...or as a module:
uv run python -m crm_core --help
```

The CLI and API share **one database: `data/crm.db` at this repository root**.
The path does not depend on which app directory you launch from. All launchers
use the editable `packages/crm-core` package; do not install its old wheel.

Run `uv sync` at the root and in `apps/api` after dependency changes. Start the
CLI with `uv run crm ls` at the root, and the API with `pnpm dev:api`.

For isolated tests or an intentional alternate state directory, export the same
absolute `CRM_STATE_DIR` for both processes. An API-local `.env` does not select
a separate database. Standalone installations outside this checkout default to
`~/.crm`. DuckDB may briefly lock the file while another process uses it; the
shared connection helper retries for up to five seconds.

### Web document flow

Create a client, then select that client's ID when adding a job. Names may repeat;
nonempty email addresses must be unique (case-insensitive, ignoring surrounding
spaces). Client IDs stay fixed. Edit contact details on Clients; an existing job's
client link cannot be reassigned.

Jobs offers proposal and contract PDF actions. Regenerating these documents does
not move a later-stage job backwards. Invoices supports installments, partial
payments and balances derived from the ledger. Invalid amounts, overpayments and
refunds larger than the paid amount are rejected.

The web saves invoice/payment data independently of PDF rendering. Preview and
Download use the current ledger; Download also replaces `invoice_<seq>.pdf` in
the job folder. The CLI generates the file immediately. A PDF failure therefore
does not make a successful web invoice/payment appear to have failed.

---

## Job Status Flow

```
APPLIED → PROPOSED → ACCEPTED → COMPLETED → INVOICED → PAID   (or DENIED)
```

PAID is special: it's _derived_ from the payments ledger, not set by hand. When the ledger covers an invoice's schedule total, the job auto-advances to PAID and stamps `paid_date`. Custom values (e.g. `PRO_BONO`) are accepted by `crm status` for the manual middle steps.

---

## Usage

### i. Add a job

```bash
# Creates jobs/001_acme/ + info.json. Quote the amount so $ isn't shell-expanded.
uv run crm add "Acme Corp" "Data Pipeline Script" --pay '$1,200' \
  --url "https://acme.example/jobs/1"

uv run crm ls                  # list jobs (all, by default)
uv run crm ls APPLIED          # filter by status
```

### ii. Move a job through the flow

```bash
uv run crm status 1 PROPOSED
uv run crm status 1 ACCEPTED
uv run crm contract 1   # creates contract PDF, marks ACCEPTED
uv run crm proposal 1   # creates proposal PDF, marks PROPOSED
```

> **Proposal notes sideload.** A proposal can carry job-specific context: drop a
> `"proposal_notes"` key in the job's `info.json` (plain text, newlines become
> line breaks) and `crm proposal` embeds it before the signature block, so the
> PDF aligns with whatever was agreed in the thread. Empty or absent → the
> original layout is unchanged.

### iii. Invoices: documents, schedules, and a payments ledger

An invoice is a single **document** (e.g. job 1's billing `#1`). It has two sides, each in its own table:

- `invoice_schedule` — what the client owes: one row per due milestone (installment 1 due 8/29, installment 2 due 9/29, …). Full payment is just a schedule with one row.
- `invoice_payments` — the **ledger** of what's been received: one row per payment, optionally linked to a schedule line. Refunds are negative rows; overpayments leave a balance sitting on the job.

The invoice **status is never stored** — it's derived from those two tables:

| Status    | When                                                                 |
| --------- | -------------------------------------------------------------------- |
| `SENT`    | schedule emitted, nothing received yet                               |
| `PARTIAL` | at least one line partially or fully paid, but the doc isn't settled |
| `OVERDUE` | a schedule line is past its due date and its ledger is short         |
| `PAID`    | the ledger covers the schedule total                                 |

This removes the "got paid but forgot to flip the status" failure mode — there is nothing to remember. The invoice PDF is regenerated on each payment as a **living document** (schedule / paid-so-far / balance), so the client sees the balance come down over the installment plan.

```bash
# Issue an invoice (writes invoice_<seq>.pdf + records it)
uv run crm invoice 1 '$1,200'

# Or break it into installments — one document with N due rows:
uv run crm invoice 1 '$1,200' --installments 3          # 3 lines of $400, ~monthly
uv run crm invoice 1 '$1,200' --installments 3 --on 31   # anchor on the 31st (Feb -> 28/29)
uv run crm invoice 1 '$1,200' --due 9/30/24              # single invoice, explicit due date
uv run crm invoice 1 '$1,200' --memo "Data pipeline build + handoff"

# List invoices. Status filters against the derived status.
uv run crm invoices
uv run crm invoices --status overdue    # past-due and not yet covered
```

### iv. Record a payment

```bash
# With no options, pays the next unpaid schedule line in full, today.
uv run crm pay 1 1                  # pays the next unpaid line of job 1's doc #1
uv run crm pay 1 1 --line 2         # pay a specific scheduled line
uv run crm pay 1 1 --amount 600     # a partial payment (balance stays open)
uv run crm pay 1 1 --date 8/15/24   # backdate the payment

# When the ledger covers the schedule total, the job auto-advances to PAID.
```

### v. The timeline view

```bash
# See a job's status, milestone dates, and full lifecycle event log
uv run crm show 1
```

### vi. Meetings

```bash
# Add a meeting note for a job (date as M/D/YY or YYYY-MM-DD; time accepts "9:00am", "4:45pm", "16:30")
uv run crm meeting add 1 9/1/24 9:00am "Kickoff Call" "Discussed scope and timeline"
uv run crm meeting add 1 9/1/24 4:45pm "Kickoff email follow-up" "Sent recap + next steps"
uv run crm meeting ls 1
```

### vii. Client profiles

```bash
# Add a job with a city to disambiguate same-named clients
uv run crm add "Jane Doe" "Bathroom Remodel" --city "San Jose"
uv run crm add "Jane Doe" "Kitchen Update" --city "San Francisco"

# List all clients
uv run crm user ls

# View or update a client's profile (address, email, phone, etc.)
uv run crm user edit 1 --address "101 S Market St" --email "jane@sj.example" --phone "408-555-1234"
uv run crm user edit 1                          # view-only: prints the full profile
```

Client profiles are created automatically when you `crm add` a job — no extra step. The address, city, state, and postal code are used by the invoice PDF's To: block, so filling in `crm user edit` once means every future invoice renders correctly.

---

## Deferred — built storage, no UI yet

These are modeled in the schema and services but have no dedicated CLI command — they'll be surfaced when a real case lands, not speculatively.

- **Refunds** — a refund is a negative `invoice_payments` row; `record_payment` already accepts a negative `--amount`. A dedicated `crm refund` is a thin wrapper waiting to be written.
- **Cancellation / write-off** — a SENT invoice could be written off as a ledger row with a derived status; the shape is decided, the command isn't.
- **Incremental / multi-document billing** — distinct milestones across separate invoice documents, with structured line items (`invoice_lines` table). Wait for a real incremental project; upgrading the free-text `memo` to structured lines is an additive schema 4 → 5 move.

The full work log and rationale live in `current-context.md` and `TODO.md`.
