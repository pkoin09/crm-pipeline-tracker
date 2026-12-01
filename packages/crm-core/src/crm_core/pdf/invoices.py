"""Invoice PDF builder (living document: schedule + payments ledger).

Rendered once at creation and regenerated on each payment so the client sees the
same doc evolving ("month one documented, balance down"). A re-render *overwrites*
the previous PDF — for an invoice that's correct (it's a living document); static
artifacts like proposals/contracts still want versioning (out of scope here, see
docs/design-notes.md#pdf-versioning-open).

Rendered via weasyprint (HTML → PDF) so the invoice can carry the card / To-From
/ striped-table look. The HTML and its CSS are fully self-contained: no external
stylesheet or CDN; the logo is embedded — keeps the PDF offline-first. The
``schedule`` (what's due) and ``payments`` (what's been received) are passed in,
so the builder stays pure of the DB and testable in isolation. fpdf2 stays in
use for proposals/contracts (see ``pdf/contracts.py``, ``pdf/proposals.py``).
"""

import html
import base64
import logging
from pathlib import Path
from decimal import Decimal
from crm_core.invoice_ledger import line_coverage
from crm_core.pdf.base import LOGO_PATH

import crm_core.config as cfg
from weasyprint import HTML

log = logging.getLogger(__name__)
LOGO_DATA_URI = "data:image/svg+xml;base64," + base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")


def _build_to_address(client: str, user: dict | None) -> str:
    """Render the 'To:' address block for the invoice.

    Uses the full user profile (address/city/state/zip/country) when available;
    falls back to just the client name string if the profile is absent or empty —
    same as the original single-name behaviour.
    """
    lines: list[str] = []
    if user and user.get("address"):
        lines.append(html.escape(str(user["address"])))
    # City / state / postal line
    loc_parts = [p for p in (
        (user or {}).get("city"),
        (user or {}).get("state"),
        (user or {}).get("postal_code"),
    ) if p]
    if loc_parts:
        lines.append(html.escape(", ".join(loc_parts)))
    if (user or {}).get("country"):
        lines.append(html.escape(str(user["country"])))
    # Always lead with the name (falls back to the job's client field).
    name = (user or {}).get("name") or client
    prefix = html.escape(str(name) or "")
    return (prefix + "<br>" + "<br>".join(lines)) if lines else prefix


def invoice_html(
    job_id: int,
    seq: int,
    client: str,
    title: str,
    total: str,
    schedule: list[dict],
    payments: list[tuple],
    user: dict | None = None,
    doc_date: str | None = None,
    memo: str | None = None,
    invoice_number: str | None = None,
) -> str:
    """Build the self-contained invoice HTML (head + body) from schedule + ledger.

    Pure of the filesystem and the DB — factored out so callers can assert the
    rendered *content* (schedule rows, per-line balance, totals, sender) lands in
    the document without needing a PDF text-extraction library. The same string
    is what :func:`build_invoice_pdf` hands to weasyprint.

    ``user`` is the client profile dict (name, address, city, state, postal_code,
    country, email, phone) from the ``users`` table; when present and populated
    the To: block renders a full address instead of just the name.
    """
    # Per-line coverage so we can show the balance remaining per schedule line.
    coverage = line_coverage([(row["line"], row["amount"]) for row in schedule],
                             [(p[1], p[2]) for p in payments])

    def _money(v) -> str:
        return f"${Decimal(str(v)):.2f}"

    rows_html: list[str] = []
    for row in schedule:
        ln = row["line"]
        due = row["due_date"]
        amt = Decimal(str(row["amount"]))
        paid = coverage.get(ln, Decimal("0"))
        bal = amt - paid
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(str(ln))}.</td>"
            f"<td>{html.escape(str(due))}</td>"
            f"<td class='num'>{_money(amt)}</td>"
            f"<td class='num'>{_money(paid) if paid else '&mdash;'}</td>"
            f"<td class='num bal'>{_money(bal)}</td>"
            "</tr>"
        )
    total_paid = sum((Decimal(str(p[2])) for p in payments), Decimal("0"))
    rows_html.append(
        "<tr class='total'>"
        "<td colspan='2'>Total</td>"
        f"<td class='num'>{_money(total)}</td>"
        f"<td class='num'>{_money(total_paid)}</td>"
        f"<td class='num bal'>{_money(Decimal(str(total)) - total_paid)}</td>"
        "</tr>"
    )

    sender = cfg.SENDER
    sender_lines = [v for v in (sender.get("name"), sender.get("address")) if v]
    city_state = ", ".join(p for p in (sender.get("city"), sender.get("state")) if p)
    if city_state:
        sender_lines.append(city_state)
    if sender.get("country"):
        sender_lines.append(sender["country"])
    sender_html = "<br>".join(html.escape(line) for line in sender_lines) or "&mdash;"

    to_html = _build_to_address(client, user)

    body = (
        f'<img class="logo" src="{LOGO_DATA_URI}" alt="Portfolio logo">'
        f"<h1>{html.escape(invoice_number) if invoice_number else f'Invoice #{job_id}-{seq}'}</h1>"
        f"<p class='re'>RE: {html.escape(str(title) or '')}</p>"
        + (f"<p>Issued: {html.escape(str(doc_date))}</p>" if doc_date else "")
        + (f"<p class='memo'>{html.escape(memo)}</p>" if memo else "")
        + "<table class='parties'><tr>"
        "<td><span class='label'>To:</span><br>"
        f"{to_html}</td>"
        "<td><span class='label'>From:</span><br>"
        f"{sender_html}</td>"
        "</tr></table>"
        "<table class='ledger'>"
        "<thead><tr><th>#</th><th>Payments due</th>"
        "<th class='num'>Amount</th><th class='num'>Paid</th>"
        "<th class='num'>Balance</th></tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table>"
        "<p class='thanks'>Thank you for your business.</p>"
    )
    return _wrap_html(body)


def build_invoice_pdf(
    job_id: int,
    seq: int,
    client: str,
    title: str,
    total: str,
    schedule: list[dict],
    payments: list[tuple],
    folder_path: str,
    user: dict | None = None,
    doc_date: str | None = None,
    memo: str | None = None,
    invoice_number: str | None = None,
) -> str:
    """Write invoice_<seq>.pdf rendering the schedule + ledger; return the path.

    ``schedule`` is ``[{"line", "due_date", "amount"}, ...]`` (the "payments due"
    side). ``payments`` is ``[(id, line, amount, paid_date, notes), ...]`` (the
    ledger). The balance column is computed from the two. Stays pure of the DB —
    callers pass the rows from the service so the builder can be tested in
    isolation.

    ``user`` is the client profile dict (name, address, city, state, postal_code,
    country, email, phone) from the ``users`` table; when present the To: block
    renders a full address instead of just the client name.
    """
    out = Path(folder_path) / f"invoice_{seq}.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = invoice_html(job_id, seq, client, title, total, schedule, payments, user=user, doc_date=doc_date, memo=memo, invoice_number=invoice_number)
    HTML(string=doc).write_pdf(str(out))
    log.info("Rendered invoice PDF (job #%s doc #%s) at %s", job_id, seq, out)
    return str(out)


def _wrap_html(body: str) -> str:
    """Wrap the invoice fragment in a styled, self-contained HTML document."""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<style>
  @page {{ size: letter; margin: 1.5cm 2cm; }}
  body {{ font-family: -apple-system, "Helvetica Neue", Arial, sans-serif;
         color: #1a1a1a; font-size: 11pt; }}
  h1 {{ font-size: 18pt; margin: 0 0 4pt; letter-spacing: .5pt; }}
  .logo {{ display: block; width: 18mm; height: auto; margin-bottom: 5mm; }}
  .re {{ color: #555; margin: 0 0 14pt; }}
  .parties {{ width: 100%; border-collapse: collapse; margin-bottom: 14pt; }}
  .parties td {{ width: 50%; vertical-align: top; padding: 8pt 10pt;
                 border: 1px solid #e3e3e3; }}
  .parties .label {{ font-weight: bold; color: #777; font-size: 9pt;
                     text-transform: uppercase; letter-spacing: 1px; }}
  .parties td:first-child {{ background: #f8f9fa; }}
  .ledger {{ width: 100%; border-collapse: collapse; margin-top: 6pt; }}
  .ledger th, .ledger td {{ padding: 6pt 8pt; border-bottom: 1px solid #ececec; }}
  .ledger thead th {{ text-align: left; color: #555; font-size: 9pt;
              text-transform: uppercase; letter-spacing: 1px;
              border-bottom: 2px solid #cfcfcf; }}
  .ledger tbody tr:nth-child(odd) td {{ background: #fbfbfc; }}
  .ledger .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .ledger .bal {{ font-weight: 600; }}
  .ledger .total td {{ font-weight: bold; border-top: 2px solid #cfcfcf;
                        background: #f4f5f7; }}
  .memo {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
  .thanks {{ margin-top: 18pt; color: #555; font-style: italic; }}
</style></head>
<body>{body}</body></html>"""
