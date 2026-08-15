# CRM App

Minimal freelance CRM & pipeline CLI built on [Typer](https://typer.tiangolo.com/),
[Rich](https://rich.readthedocs.io/), [DuckDB](https://duckdb.org/), and
[fpdf2](https://pyfpdf.github.io/fpdf2/) for document generation.

## Structure

```
├── data/                    <-- runtime data (gitignored)
│   └── crm.db               <-- DuckDB database (jobs + invoices)
├── jobs/                    <-- auto-created per-job folders (gitignored)
│   └── 001_acme_corp/
│       ├── info.json        <-- raw JSON capture of the job
│       ├── contract.pdf
│       ├── invoice.pdf
│       └── proposal.pdf
├── logs/                    <-- log output (gitignored)
│   └── crm.log
├── pyproject.toml
└── src/crm/                 <-- the application package
    ├── __main__.py          <-- enables `python -m crm`
    ├── cli.py               <-- Typer app + command wiring
    ├── config.py            <-- paths, constants, logging setup
    ├── db.py                <-- get_db() + schema
    ├── models.py            <-- Job/Invoice dataclasses + status enums
    ├── utils.py             <-- clean_amount() and other helpers
    ├── commands/            <-- thin Typer command wrappers
    ├── services/            <-- business logic (jobs, invoices)
    └── pdf/                 <-- PDF builders (base, contracts, invoices, proposals)
```

## Commands

`add`, `ls`, `status`, `contract`, `invoice`, `invoices`, `pay`, `proposal`, `meeting`

## Job status flow

APPLIED -> PROPOSED -> ACCEPTED -> COMPLETED -> INVOICED -> PAID (or DENIED).

Custom values (e.g. PRO_BONO) are accepted.

## Usage

```bash
uv sync                       # install the package + dependencies into .venv

# Run via the `crm` console script:
uv run crm --help

# ...or as a module:
uv run python -m crm --help

# Add a job (creates jobs/001_acme_corp/ + info.json)
uv run crm add "Acme Corp" "Data Pipeline Script" --pay '$1,200' \
  --url "https://acme.example/jobs/1"

# List jobs by status
uv run crm ls APPLIED

# Move a job to a new status
uv run crm status 1 ACTIVE

# Generate a contract PDF for a job
uv run crm contract 1

# Generate a proposal PDF for a job
uv run crm proposal 1

# Issue an invoice for a job (writes invoice.pdf + records it)
# NOTE: quote the amount so the shell doesn't expand $1.
uv run crm invoice 1 '$1,200'

# Or break it into installments — one invoice document with a schedule of N
# due rows (spreads monthly by default, clamping to month end):
uv run crm invoice 1 '$1,200' --installments 3          # 3 lines of $400, ~monthly
uv run crm invoice 1 '$1,200' --installments 3 --on 31   # anchor on the 31st (Feb -> 28/29)
uv run crm invoice 1 '$1,200' --due 9/30/24              # single invoice, explicit due date
uv run crm invoice 1 '$1,200' --memo "Data pipeline build + handoff"

# List invoices. Status (SENT/PARTIAL/OVERDUE/PAID) is derived from the
# schedule + payments ledger, not stored — so it can't go stale.
uv run crm invoices
uv run crm invoices --status overdue    # past-due and not yet covered

# Record a payment against an invoice. With no options, pays the next unpaid
# schedule line in full, today. --line / --amount / --date override.
uv run crm pay 1 1                  # pays the next unpaid line of job 1's doc #1
uv run crm pay 1 1 --line 2         # pay a specific scheduled line
uv run crm pay 1 1 --amount 600     # a partial payment (balance stays open)
uv run crm pay 1 1 --date 8/15/24    # backdate the payment
# When the ledger covers the schedule total, the job is auto-advanced to PAID.
```

## Invoices: documents, schedules, and a payments ledger

An invoice is a single **document** (e.g. job 1's billing `#1`). It has two
sides, each stored in its own table:

- **`invoice_schedule`** — what the client owes: one row per due milestone
  (installment 1 due 8/29, installment 2 due 9/29, …). Full payment is just a
  schedule with one row.
- **`invoice_payments`** — the **ledger** of what's been received: one row per
  payment, optionally linked to a schedule line. Refunds are negative rows;
  overpayments leave a balance sitting on the job.

The invoice **status is never stored** — it's derived from those two tables:

| Status   | When                                                                 |
|----------|----------------------------------------------------------------------|
| `SENT`   | schedule emitted, nothing received yet                              |
| `PARTIAL`| at least one line partially or fully paid, but the doc isn't settled |
| `OVERDUE`| a schedule line is past its due date and its ledger is short        |
| `PAID`   | the ledger covers the schedule total                                 |

This removes the "got paid but forgot to flip the status" failure mode — there
is nothing to remember. The invoice PDF is regenerated on each payment as a
**living document** (schedule / paid-so-far / balance), so the client sees the
balance come down over the installment plan.

> Refunds and cancellations have *storage* in this model (a negative ledger
> row / a derived write-off) but no dedicated CLI command yet — they'll be
> surfaced when a real case lands. Incremental billing across multiple
> separate documents is likewise deferred.

## Job progress example

```bash
# Apply a job then move through the canonical flow:
uv run crm add "Acme Corp" "Data Pipeline" --pay '$1,200' --url "https://acme.example/"
uv run crm add "Sheri" "Portfolio" --pay 'PRO-BONO' --url "https://sheri.example/"
uv run crm ls APPLIED
uv run crm status 1 PROPOSED
uv run crm status 1 ACCEPTED
uv run crm contract 1   # creates contract PDF, marks ACCEPTED
uv run crm proposal 1   # creates proposal PDF, marks PROPOSED
uv run crm invoice 1 '$1,200'            # creates invoice PDF (job 1, doc #1), marks INVOICED
uv run crm invoice 1 '$1,200' --installments 3   # same total, 3 installments scheduled
uv run crm pay 1 1        # pays the next unpaid schedule line → derived PAID when the ledger covers the schedule
```

## Timeline

```bash
# See a job's status, milestone dates, and full lifecycle event log
uv run crm show 1
```

## Meetings

```bash
# Add a meeting note for a job (date as YYYY-MM-DD; time accepts "9:00am", "4:45pm", "16:30")
uv run crm meeting add 1 2024-09-01 9:00am "Kickoff Call" "Discussed scope and timeline"
uv run crm meeting add 1 2024-09-01 4:45pm "Kickoff extension Call" "Discussed the team and timeline extension"
uv run crm meeting add 1 2024-09-01 5:00pm "On call rules" "Discussed contact info when needed off working hours"

# List all meetings (or filter by job)
uv run crm meeting ls               # all meetings
uv run crm meeting ls --job 1      # meetings for job #1
```

### Meeting flow example

```bash
# Add a job (if not already present)
uv run crm add "Acme Corp" "Data Pipeline" --pay '$1,200' --url "https://acme.example/jobs/1"

# Add a meeting for that job (id 1)
uv run crm meeting add 1 2024-09-02 "Kickoff Call" "Discussed scope and timeline"

# List meetings for the job
uv run crm meeting ls --job 1
```

Money values are normalized on input — `--pay '$1,200'`, `--pay '1,200'`, and
`--pay 1200` all store identically as `1200`.

Run from the project directory (paths under `data/`, `jobs/`, `logs/` resolve
relative to the project root).
