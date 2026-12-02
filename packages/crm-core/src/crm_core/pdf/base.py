"""Low-level PDF helpers built on fpdf2."""

import logging
from pathlib import Path

from fpdf import FPDF
from fpdf.enums import XPos, YPos

log = logging.getLogger(__name__)

LOGO_PATH = Path(__file__).parent / "assets" / "logo.svg"


class BrandedPDF(FPDF):
    """Keep the portfolio mark above the content on every page."""

    def header(self):
        self.image(str(LOGO_PATH), x=self.l_margin, y=self.t_margin, w=18)
        self.set_y(self.t_margin + 22)


def pdf_text(value) -> str:
    """Fold text into latin-1 so fpdf's core fonts never choke on unicode."""
    return str(value).encode("latin-1", "replace").decode("latin-1")


def write_pdf(path: str, title: str, lines: list[str]) -> None:
    """Render a branded PDF with a title and body lines."""
    log.debug("Writing PDF to %s (title=%r)", path, title)
    pdf = BrandedPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    # new_x=LMARGIN keeps the cursor on the left margin after each cell so the
    # next multi_cell(0, ...) (full width) never runs out of horizontal space.
    pdf.multi_cell(0, 10, pdf_text(title) or " ", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.ln(4)
    pdf.set_font("Helvetica", size=12)
    for line in lines:
        pdf.multi_cell(0, 8, pdf_text(line) or " ", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.output(path)
