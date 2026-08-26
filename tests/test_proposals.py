"""Proposal PDF builder — the proposal_notes sideload behavior.

``crm proposal`` reads an optional ``proposal_notes`` key from the job's
``info.json`` and embeds it before the signature block. These tests pin both
that injection (end-to-end through the command) and the original layout from
``build_proposal_pdf`` when the key is absent/empty, so a regression can't
silently drop the notes or reorder the block.
"""

import json
from pathlib import Path

from crm_core.commands.proposals import proposal
from crm_core.pdf import proposals
from crm_core.services.jobs import add_job


def _capture_write_pdf(monkeypatch):
    """Replace proposals.write_pdf with a recorder; return the sink dict."""
    captured = {}

    def fake(path, title, lines):
        captured["title"] = title
        captured["lines"] = list(lines)

    monkeypatch.setattr(proposals, "write_pdf", fake)
    return captured


# --- build_proposal_pdf: content ordering ----------------------------------------


def test_empty_notes_preserves_original_layout(monkeypatch):
    """No notes -> 'We look forward' is immediately followed by the signatures."""
    captured = _capture_write_pdf(monkeypatch)
    proposals.build_proposal_pdf(
        1, "Acme", "Pipeline", "$1,200", "https://acme/x", "/tmp", extra_notes=""
    )
    lines = captured["lines"]
    idx = lines.index(
        "We look forward to working together. This proposal is valid for 14 days."
    )
    assert lines[idx + 1: idx + 3] == [
        "Signature (Freelancer): ____________________   Date: __________",
        "Signature (Client):     ____________________   Date: __________",
    ]


def test_notes_inserted_before_signature_block(monkeypatch):
    """Notes land after the 'look forward' line and before the signatures."""
    captured = _capture_write_pdf(monkeypatch)
    proposals.build_proposal_pdf(
        1,
        "Acme",
        "Pipeline",
        "$1,200",
        "https://acme/x",
        "/tmp",
        extra_notes="Scope: build + handoff. 3-week turnaround.",
    )
    lines = captured["lines"]
    lf = lines.index(
        "We look forward to working together. This proposal is valid for 14 days."
    )
    sig = lines.index(
        "Signature (Freelancer): ____________________   Date: __________"
    )
    assert lf < sig
    # The notes paragraph + a trailing blank line sit between the two anchors.
    assert lines[lf + 1: sig] == [
        "Scope: build + handoff. 3-week turnaround.",
        "",
    ]


def test_multiline_notes_preserve_breaks(monkeypatch):
    """Newlines in the notes become distinct content lines."""
    captured = _capture_write_pdf(monkeypatch)
    notes = "Line one.\nLine two.\n\nLine four."
    proposals.build_proposal_pdf(1, "Acme", "T", "$1", "", "/tmp", extra_notes=notes)
    lines = captured["lines"]
    assert "Line one." in lines
    assert "Line two." in lines
    assert "Line four." in lines


# --- proposal command: end-to-end info.json sideload ---------------------------


def test_proposal_command_embeds_info_json_notes(monkeypatch):
    """`crm proposal` reads proposal_notes from info.json and embeds them."""
    captured = _capture_write_pdf(monkeypatch)
    job_id, folder_path = add_job("Acme Corp", "Data Pipeline", "", "$1,200", city="NYC")

    info_path = Path(folder_path) / "info.json"
    data = json.loads(info_path.read_text())
    data["proposal_notes"] = "Client wants a 3-month timeline."
    info_path.write_text(json.dumps(data))

    # proposal() does a lazy `from crm_core.pdf.proposals import build_proposal_pdf`,
    # so write_pdf (above) is the seam we intercept.
    proposal(job_id)

    assert "Client wants a 3-month timeline." in captured["lines"]


def test_proposal_command_without_notes_keeps_original_layout(monkeypatch):
    """No proposal_notes key -> signatures follow the 'look forward' line."""
    captured = _capture_write_pdf(monkeypatch)
    job_id, _ = add_job("Acme Corp", "Data Pipeline", "", "$1,200", city="NYC")

    proposal(job_id)

    lines = captured["lines"]
    lf = lines.index(
        "We look forward to working together. This proposal is valid for 14 days."
    )
    assert lines[lf + 1: lf + 3] == [
        "Signature (Freelancer): ____________________   Date: __________",
        "Signature (Client):     ____________________   Date: __________",
    ]
