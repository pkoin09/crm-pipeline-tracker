# Design Notes

Short records of the decisions that code comments and tests point to. Each section says what was decided and why, in a few lines. The code is the detail.

---

## Contents

1. [Invoices: One Living Document per Bill](#invoices-one-living-document-per-bill)
2. [Job History: Event Log Plus a Fast Projection](#job-history-event-log-plus-a-fast-projection)
3. [Human Date Input](#human-date-input)
4. [Installment Due Dates Clamp to Month End](#installment-due-dates-clamp-to-month-end)
5. [Client Profiles and Same-Name Clients](#client-profiles-and-same-name-clients)
6. [Database Lock Handling](#database-lock-handling)
7. [PDF Versioning (Open)](#pdf-versioning-open)
8. [The Messages Command](#the-messages-command)

---

## Invoices: One Living Document per Bill

- **Numbered per job, not globally.** An invoice is keyed on `(job_id, seq)`, where `seq` is the job's Nth billing document. That's why paying takes two numbers: `crm pay <job> <seq>`. A global counter restarted after a database reset and could reuse a number, which risked recording a payment against the wrong client.
- **Schedule plus ledger.** One invoice row is the document. What's owed lives in `invoice_schedule` (one row per due line), and what's been received lives in `invoice_payments`. Full payment is just a one-line schedule, and installments are N lines on the same document. Earlier versions stored each installment as its own invoice, which is what this replaced.
- **Status is derived, never stored.** SENT, PARTIAL, OVERDUE, and PAID are computed from the schedule and the ledger, so a status can't drift out of step with the money. Refunds are negative ledger rows, and an overpayment leaves a positive balance. Neither needs a status of its own.
- **$0 invoices are paid on creation.** A pro-bono invoice is already settled, so the job moves straight to PAID instead of waiting for a `crm pay` with nothing to pay. Paying an already-settled invoice prints a calm note rather than an error.
- **The PDF is re-rendered on each payment**, so the client sees the balance come down on the same document.

## Job History: Event Log Plus a Fast Projection

- **`job_events` is the source of truth.** Every milestone (applied, proposed, contracted, invoiced, paid, meetings, status changes) is an appended row with a timestamp and an optional document path. One model covers every kind of event, and `crm show` is a simple query over it. Date columns on `jobs` were rejected because installments mean one job can have several invoice dates.
- **`jobs` keeps the current state for speed.** `jobs.status` and the milestone date columns are a projection of the log, updated when status changes. `crm ls` is meant as "what's on my list right now" and reads them directly. The log answers "when did this happen" and holds the full history.

## Human Date Input

DuckDB's `CAST('9/1/24' AS DATE)` reads `9` as the year and stores `0009-01-24`, and `09/01/2024` fails outright. So every date typed into the CLI goes through `utils.parse_date` first, which normalizes `9/1/24`, `9-1-24`, and `2024-09-01` to `YYYY-MM-DD` before anything reaches the database.

## Installment Due Dates Clamp to Month End

Installments can anchor on a day of the month (`--on 31`). Months that don't have that day settle on their last day, so the 31st becomes Feb 28 or 29 and Apr 30. Skipping the month or rolling into the next one would move a due date by weeks.

## Client Profiles and Same-Name Clients

Clients are rows in `users`, and each job points to one. Two clients with the same name are separate profiles, and the city is shown wherever they could be confused. The full address lives on the profile so invoice PDFs can render a proper To: block. Adding a job for a name that already exists stops and asks for `--client-id` or `--new-client`, because a shared name isn't proof that it's the same person.

## Database Lock Handling

DuckDB holds an exclusive lock per connection, so two commands at once (or the CLI while the API is running) can collide. `get_db` retries for a few seconds and then raises a clear "close the other process and retry" error instead of a raw traceback. A read-only fallback was tried and left out on purpose: on the DuckDB build in use, a read-only open fails immediately against a writer, and a held read-only connection blocks writers with no retry. That would make working in several terminals worse, not better.

## PDF Versioning (Open)

Proposal and contract PDFs are written to fixed filenames in the job folder, so regenerating one overwrites the previous file. The event log records each generation with a timestamp, but the old file is gone. Invoices are meant to be overwritten, because they're living documents. Versioning proposals and contracts (versioned filenames or a documents table) is still open.

## The Messages Command

Meetings, calls, and emails are all stored as meetings: a title, a date and time, and notes against a job. `crm messages ls <job>` shows one job's meetings as a conversation thread, oldest first, so you can see where a conversation left off without reading the full timeline from `crm show`. The web app's Messages page shows the same records.
