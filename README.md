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

`add`, `ls`, `status`, `contract`, `invoice`, `invoices`, `pay`, `proposal`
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

# Mark an invoice as paid
uv run crm pay 1
## Job progress example

# Apply a job then move through the canonical flow:
uv run crm add "Acme Corp" "Data Pipeline" --pay '$1,200' --url "https://acme.example/jobs/1"
uv run crm ls APPLIED
uv run crm status 1 PROPOSED
uv run crm status 1 ACCEPTED
uv run crm contract 1   # creates contract PDF, marks ACCEPTED
uv run crm proposal 1   # creates proposal PDF, marks PROPOSED
uv run crm invoice 1 '$1,200'   # creates invoice PDF, marks INVOICED
uv run crm pay 1          # marks invoice PAID, advances job to PAID when all invoices paid
```

Money values are normalized on input — `--pay '$1,200'`, `--pay '1,200'`, and
`--pay 1200` all store identically as `1200`.

Run from the project directory (paths under `data/`, `jobs/`, `logs/` resolve
relative to the project root).
