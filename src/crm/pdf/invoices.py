"""Invoice PDF builder (living document: schedule + payments ledger).

Rendered once at creation and regenerated on each payment so the client sees the
same doc evolving ("month one documented, balance down"). A re-render *overwrites*
the previous PDF — for an invoice that's correct (it's a living document); static
artifacts like proposals/contracts still want versioning (out of scope here, see
current-context.md BUG-2).
"""

import logging
from pathlib import Path

from crm.pdf.base import write_pdf

log = logging.getLogger(__name__)


def build_invoice_pdf(
    job_id: int,
    seq: int,
    client: str,
    title: str,
    total: str,
    schedule: list[dict],
    payments: list[tuple],
    folder_path: str,
) -> str:
    """Write invoice_<seq>.pdf rendering the schedule + ledger; return the path.

    ``schedule`` is ``[{"line", "due_date", "amount"}, ...]`` (the "payments due"
    side). ``payments`` is ``[(id, line, amount, paid_date, notes), ...]`` (the
    ledger). The balance column is computed from the two. Stays pure of the DB —
    callers pass the rows from the service so the builder can be tested in
    isolation.
    """
    out = Path(folder_path) / f"invoice_{seq}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)

    lines = [
        f"Invoice #{job_id}-{seq}",
        f"BILL TO: {client}",
        f"RE: {title}",
        f"TOTAL: {total}",
        "",
        "Work done / line items:",
        "  (see job folder; captured in the invoice memo)",
        "",
        "Installments",
        "Payments due        | Payments made        | Balance",
        "--------------------|----------------------|--------",
    ]

    # Per-line coverage so we can show the balance remaining per schedule line.
    coverage: dict[int, float] = {}
    for _pid, pline, pamt, _pdate, _pnotes in payments:
        if pline is not None:
            coverage[pline] = coverage.get(pline, 0.0) + float(pamt)

    for row in schedule:
        ln = row["line"]
        due = row["due_date"]
        amt = float(row["amount"])
        paid = coverage.get(ln, 0.0)
        bal = amt - paid
        made = f"${paid:.2f} on {due}" if paid else "-"
        lines.append(f"{ln}. {due}  ${amt:.2f} | {made:<20} | ${bal:.2f}")

    total_paid = sum(float(p[2]) for p in payments)
    lines.append("                    |                      |")
    lines.append(f"Total      ${float(total):.2f} | ${total_paid:<20.2f} | ${float(total) - total_paid:.2f}")
    lines.append("")
    lines.append("Thank you for your business.")

    write_pdf(str(out), f"Invoice #{job_id}-{seq}", lines)
    log.info("Rendered invoice PDF (job #%s doc #%s) at %s", job_id, seq, out)
    return str(out)
