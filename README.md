# CRM Pipeline Tracker 🗂️

CRM is a private, local-first web app and CLI that keeps a freelance pipeline honest — from the first application through proposals, contracts, invoices, and getting paid. I built it because a spreadsheet doesn't remind you to follow up, and a SaaS CRM won't run offline on a laptop with no network. It's built on **DuckDB** for the single-file database, **Next.js** + **FastAPI** for the web app, **Typer** + **Rich** for the console, **fpdf2** for proposal/contract PDFs, and **WeasyPrint** for invoice PDFs. Everything lives in one project folder — nothing syncs anywhere, and no credentials ever leave your machine.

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
   - i. [Web document flow](#web-document-flow)
   - ii. [Search, pipeline, and messages](#search-pipeline-and-messages)
   - iii. [Invoice numbers](#invoice-numbers)
   - iv. [Styling and logo](#styling-and-logo)
   - v. [Verification](#verification)
5. [Job Status Flow](#job-status-flow)
6. [Usage](#usage)
   - i. [Add a job](#i-add-a-job)
   - ii. [Move a job through the flow](#ii-move-a-job-through-the-flow)
   - iii. [Invoices: documents, schedules, and a payments ledger](#iii-invoices-documents-schedules-and-a-payments-ledger)
   - iv. [Record a payment](#iv-record-a-payment)
   - v. [The timeline view](#v-the-timeline-view)
   - vi. [Meetings](#vi-meetings)
   - vii. [Client profiles](#vii-client-profiles)
7. [Deferred: built storage, no UI yet](#deferred--built-storage-no-ui-yet)
8. [Design Notes](docs/design-notes.md): why invoices, history, dates, and locking work the way they do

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
- **Jobs by name, not just number.** `meeting`, `messages`, and `show` take part of the client name or job title as well as an ID, so `crm meeting add jane ...` works without a trip to `crm ls` first. (Billing commands still take the ID on purpose, for now.) A whole-word match wins (`jane` picks Jane Doe over Janet), and a genuinely ambiguous name lists the candidates and saves nothing.
- **Client profiles with same-name disambiguation.** Two clients named "Jane Doe" from different cities are distinct users with full address/contact info — invoice PDFs render the correct To: block, and `crm ls` shows the city to tell them apart.

---

## System Architecture

```md
├── apps/
│ ├── web/ # Next.js dashboard, clients, jobs, invoices, messages, analytics
│ ├── api/ # FastAPI routes + API tests
│ └── cli/ # CLI launcher using the shared core (mirrors crm_core/commands)
├── packages/
│ ├── crm-core/src/crm_core/
│ │ ├── cli.py # Typer command wiring
│ │ ├── commands/ # thin Typer wrappers; job_ref.py turns "7" or "jane" into a job
│ │ ├── config.py # shared runtime paths and settings
│ │ ├── db.py # DuckDB connection + schema guard
│ │ ├── services/ # shared business logic
│ │ └── pdf/ # PDF builders + bundled logo asset
│ └── shared-types/ # shared API types
├── data/crm.db # the single runtime database (gitignored)
├── jobs/001_acme/ # job capture and PDFs (gitignored)
├── logs/crm.log # local logs (gitignored)
├── tests/ # core/CLI pytest tests with isolated temporary state
├── package.json # web/API development commands
└── pyproject.toml # root CLI installation
```

---

## Getting Started

```bash
# Requires Python 3.12+, uv, Node.js 20+, and pnpm 9.
uv sync
pnpm install
(cd apps/api && uv sync)

# Start both the web app and API:
pnpm dev

# Or use the CLI from the repository root:
uv run crm --help
uv run crm ls
```

Open [the web app](http://localhost:3000) or [API documentation](http://localhost:8000/docs).
The app is intended for local use, without authentication; do not expose it publicly.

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

### Search, pipeline, and messages

Client search matches name, email, city, or client ID (including `#ID`). Input stays
focused while results refresh. The web refreshes data when focused and every
15 seconds while visible so CLI changes appear without a five-minute cache delay.

Pipeline shares the same job list as invoice creation. Drag jobs through allowed
stages, including Accepted → Active. Invoiced/Paid still require actual invoices
and payments; dragging does not create those records.

Messages shows conversation and meeting notes from the shared database, newest
first, with an all-jobs or per-job filter. Open it from the sidebar or a job's
Messages link. **Log message** opens a form to record a call, email, or meeting:
pick the job by client name, and the date and time default to now. When the page
is filtered to one job, that job is preselected. The dashboard's **Log Message**
quick action opens the same form. It's a log of conversations you had, not email
sync or a message-sending integration. `crm meeting add` writes to the same table.

### Invoice numbers

Invoices use permanent public numbers such as `INV-260831-001`: issue date
(`YYMMDD`) followed by a daily sequence shared across all jobs. Numbers are assigned
once, stay unchanged after payments, and are not reused after deletion. Installment
numbers belong to the payment schedule, not the invoice number.

Existing invoices are numbered automatically from their stored issue dates on the
next database connection. This adds a numbering table inside the same `data/crm.db`;
it does not reset the database or change invoice/payment keys. CLI payment commands
still take the job ID and internal sequence shown by `crm invoices`. Downloaded
files use the public number; existing per-job `invoice_<seq>.pdf` storage paths stay
unchanged. Regenerate saved PDFs to update their headings.

### Styling and logo

The web app uses the portfolio palette in light and dark themes, with the existing
font retained. The sidebar supports desktop collapse and a mobile drawer.

The same portfolio vector logo appears in the sidebar and generated invoices,
proposals, and contracts. The web component is
`apps/web/src/components/layout/logo.tsx`; PDF generators share
`packages/crm-core/src/crm_core/pdf/assets/logo.svg`, included in the Python package.
Neither needs access to the portfolio checkout. Existing saved PDFs keep their old
appearance until regenerated; invoice Preview/Download uses the current template.

### Verification

Run these from the repository root:

```bash
uv run pytest tests -q
(cd apps/api && uv run pytest tests -q)
pnpm --dir apps/web typecheck
pnpm --dir apps/web test
```

Python tests use temporary state directories, never the runtime `data/crm.db`.
The automated suite does not replace a browser review. For a manual check:

1. Create two same-named clients with different emails; verify duplicate emails
   (including case/whitespace variants) are rejected.
2. Select the intended client when creating a job; generate its proposal and contract.
3. Create an installment invoice, preview/download it, record a partial payment,
   then settle the balance. Check the totals and job status.
4. Check the logo in all three PDF types, both themes, sidebar collapse, and the
   mobile drawer. Review narrow-screen tables, charts, and dialogs.

---

## Job Status Flow

```
APPLIED → PROPOSED → ACCEPTED → COMPLETED → INVOICED → PAID   (or DENIED)
```

PAID is special: it's _derived_ from the payments ledger, not set by hand. A job advances to PAID and gets a `paid_date` only when payments cover all its invoice documents. A new unpaid invoice or a refund returns it to INVOICED. Custom values (e.g. `PRO_BONO`) are accepted by `crm status` for the manual middle steps.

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
uv run crm proposal 1   # generates PDF; advances APPLIED to PROPOSED
uv run crm contract 1   # generates PDF; advances early stages to ACCEPTED
# Regeneration preserves later lifecycle stages.
```

> **Proposal notes sideload.** A proposal can carry job-specific context: drop a
> `"proposal_notes"` key in the job's `info.json` (plain text, newlines become
> line breaks) and `crm proposal` embeds it before the signature block, so the
> PDF aligns with whatever was agreed in the thread. Empty or absent → the
> original layout is unchanged.

### iii. Invoices: documents, schedules, and a payments ledger

An invoice is a single **document** (e.g. job 1's billing `#1`). It has two sides, each in its own table:

- `invoice_schedule` — what the client owes: one row per due milestone (installment 1 due 8/29, installment 2 due 9/29, …). Full payment is just a schedule with one row.
- `invoice_payments` — the **ledger** of what's been received: one row per payment, optionally linked to a schedule line. Refunds are negative rows; overpayments and refunds beyond the amount paid are rejected.

The invoice **status is never stored** — it's derived from those two tables:

| Status    | When                                                                 |
| --------- | -------------------------------------------------------------------- |
| `SENT`    | schedule emitted, nothing received yet                               |
| `PARTIAL` | at least one line partially or fully paid, but the doc isn't settled |
| `OVERDUE` | a schedule line is past its due date and its ledger is short         |
| `PAID`    | the ledger covers the schedule total                                 |

This removes the "got paid but forgot to flip the status" failure mode — there is nothing to remember. The CLI regenerates the invoice PDF on payment; the web renders it on Preview or Download as a **living document** (schedule / paid-so-far / balance), so the client sees the balance come down over the installment plan.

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

# When payments cover all the job's invoices, the job auto-advances to PAID.
```

### v. The timeline view

```bash
# See a job's status, milestone dates, and full lifecycle event log
uv run crm show 1
uv run crm show jane        # same thing, by client name
```

### vi. Meetings

```bash
# Log a meeting, call, or email against a job: JOB DATE TIME TITLE [NOTES]
# JOB is an ID (1, #1) or part of the client name or job title (jane).
# Dates: M/D/YY or YYYY-MM-DD. Times: "9:00am", "4:45pm", "16:30".
uv run crm meeting add jane 9/1/24 9:00am "Kickoff Call" "Discussed scope and timeline"
uv run crm meeting add 1 9/1/24 4:45pm "Kickoff email follow-up" "Sent recap + next steps"

# Read them back
uv run crm meeting ls --job jane    # all meetings, or one job's with --job
uv run crm messages ls jane         # one job's thread, oldest first
```

The confirmation names the job (`✓ Meeting #2 → Jane Doe – Portfolio site (job #1)`), so a wrong pick is obvious. If a name matches more than one job, the command lists them with their IDs and saves nothing; rerun it with the ID. The web app's **Log message** button does the same thing with a dropdown.

### vii. Client profiles

```bash
# Add a job with a city to disambiguate same-named clients
uv run crm add "Jane Doe" "Bathroom Remodel" --city "San Jose"
uv run crm add "Jane Doe" "Kitchen Update" --city "San Francisco" --new-client

# List all clients
uv run crm user ls

# View or update a client's profile (address, email, phone, etc.)
uv run crm user edit 1 --address "101 S Market St" --email "jane@sj.example" --phone "408-555-1234"
uv run crm user edit 1                          # view-only: prints the full profile
```

The first `crm add` for an unfamiliar name creates a client profile. If the name
already exists (ignoring case and surrounding spaces), the command stops without
creating a job. Repeat with `--client-id ID` to choose an existing profile, or
`--new-client` to create a separate person. A shared name, city, or URL is not proof
of identity; the CLI will not silently reuse a profile. The address, city, state, and postal code are used by the invoice PDF's To: block, so filling in `crm user edit` once means every future invoice renders correctly.

---

## Deferred — built storage, no UI yet

These are modeled in the schema and services but have no dedicated CLI command — they'll be surfaced when a real case lands, not speculatively.

- **Refunds** — a refund is a negative `invoice_payments` row; `record_payment` already accepts a negative `--amount`. A dedicated `crm refund` is a thin wrapper waiting to be written.
- **Cancellation / write-off** — a SENT invoice could be written off as a ledger row with a derived status; the shape is decided, the command isn't.
- **Incremental / multi-document billing** — distinct milestones across separate invoice documents, with structured line items (`invoice_lines` table). Wait for a real incremental project; upgrading the free-text `memo` to structured lines is an additive schema 4 → 5 move.
