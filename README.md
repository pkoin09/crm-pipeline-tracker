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

# List invoices
uv run crm invoices
uv run crm invoices --status sent

# Mark an invoice as paid (per-job sequence number; invoice numbering is per-job)
uv run crm pay 1 1            # pays job 1's first invoice → advances job to PAID when all its invoices are paid
```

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
uv run crm invoice 1 '$1,200'   # creates invoice PDF (job 1, seq 1), marks INVOICED
uv run crm pay 1 1        # pays job 1 seq 1 → advances job to PAID when all its invoices are paid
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
