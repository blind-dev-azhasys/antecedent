#!/usr/bin/env python3
# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Make the made-up filing papers of the example application BIKE-1:

    examples/bike-1/filing/drawings.pdf               two drawing sheets (FIG. 1, FIG. 2)
    examples/bike-1/filing/cover-sheet-PTO-SB-16.pdf  a stand-in for the USPTO's provisional cover
                                                      sheet: a one-page PDF form with the same
                                                      field names as PTO/SB/16, filled in with
                                                      made-up data. It is not a USPTO form.

The specification PDF comes from Antecedent itself; make it first, reproducibly:

    TZ=UTC SOURCE_DATE_EPOCH=1798416000 FORCE_SOURCE_DATE=1 \\
      antecedent -w examples pdf BIKE-1 --filing --monofont lmmono10-regular.otf
    python scripts/make-example-papers.py

The cover sheet's page count is read from that specification.pdf.
"""

from __future__ import annotations

import sys
from pathlib import Path

from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
FILING = ROOT / "examples" / "bike-1" / "filing"
CM = 72 / 2.54


def pdf_string(s: str) -> str:
    return "(" + s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ")"


def write_pdf(path: Path, objects: list[str]) -> None:
    """objects[0] is object 1 (the catalog). Each entry is the object's body; a stream body is
    given as ('stream', dict, data)."""
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        if isinstance(body, tuple):
            _, d, data = body
            data_b = data.encode("latin-1")
            out += f"{i} 0 obj\n<< {d} /Length {len(data_b)} >>\nstream\n".encode() + data_b + b"\nendstream\nendobj\n"
        else:
            out += f"{i} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))


def text(x: float, y: float, s: str, size: int = 12) -> str:
    return f"BT /F1 {size} Tf {x:.1f} {y:.1f} Td {pdf_string(s)} Tj ET\n"


def sheet(number: int, of: int, figure: str, body: str) -> str:
    """One letter-size drawing sheet: sheet number at the top, the drawing, the label below."""
    return text(290, 792 - 3.0 * CM, f"{number}/{of}") + "1 w\n" + body + text(275, 2.2 * CM, figure, 14)


def chain_drawing() -> str:
    """FIG. 1: a bicycle chain 10 (a row of links) and an applicator 12 above it."""
    d = []
    y = 430
    for i in range(8):  # links: rounded plates drawn as rectangles with rollers
        x = 110 + i * 48
        d.append(f"{x} {y} 44 24 re S\n")
        d.append(f"{x + 6} {y + 6} 12 12 re S\n{x + 26} {y + 6} 12 12 re S\n")
    d.append("260 470 90 50 re S\n")  # applicator body
    d.append("300 470 m 300 454 l S\n")  # wick touching the chain
    d.append("110 418 m 90 380 l S\n" + text(70, 366, "10"))
    d.append("350 510 m 400 560 l S\n" + text(404, 562, "12"))
    return "".join(d)


def applicator_section() -> str:
    """FIG. 2: section through the applicator 12: reservoir 16 and felt wick 14."""
    d = [
        "200 300 200 260 re S\n",  # outer wall
        "220 360 160 180 re S\n",  # reservoir 16
        "290 300 20 60 re S\n",  # wick 14 through the bottom
        "380 480 m 440 520 l S\n" + text(444, 522, "16"),
        "310 320 m 440 300 l S\n" + text(444, 296, "14"),
        "200 540 m 150 600 l S\n" + text(130, 604, "12"),
    ]
    return "".join(d)


def drawings(path: Path) -> None:
    pages = [sheet(1, 2, "FIG. 1", chain_drawing()), sheet(2, 2, "FIG. 2", applicator_section())]
    objs: list = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [4 0 R 6 0 R] /Count 2 >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, content in enumerate(pages):
        page_no = 4 + 2 * i
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page_no + 1} 0 R >>"
        )
        objs.append(("stream", "", content))
    write_pdf(path, objs)


def cover_sheet(path: Path, fields: dict[str, str], ticked: list[str]) -> None:
    lines = [
        "EXAMPLE ONLY - NOT A USPTO FORM",
        "A made-up stand-in for the provisional cover sheet (PTO/SB/16),",
        "with the same form-field names, filled in for the example application BIKE-1.",
        "File the real form, from uspto.gov, for a real application.",
    ]
    content = "".join(text(72, 720 - 18 * i, s, 11 if i else 14) for i, s in enumerate(lines))
    names = list(fields) + ticked
    first_field = 5
    kids = " ".join(f"{first_field + i} 0 R" for i in range(len(names)))
    objs: list = [
        f"<< /Type /Catalog /Pages 2 0 R /AcroForm << /Fields [{kids}] /NeedAppearances true "
        f"/DA (/Helv 10 Tf 0 g) /DR << /Font << /Helv 3 0 R >> >> >> >>",
        "<< /Type /Pages /Kids [4 0 R] /Count 1 >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> "
        f"/Annots [{kids}] /Contents {first_field + len(names)} 0 R >>",
    ]
    y = 640
    for name in names:
        rect = f"[300 {y} 560 {y + 14}]"
        content += text(72, y + 3, name[:40], 8)
        if name in fields:
            objs.append(
                f"<< /Type /Annot /Subtype /Widget /FT /Tx /T {pdf_string(name)} /V {pdf_string(fields[name])} "
                f"/Rect {rect} /P 4 0 R /F 4 /DA (/Helv 9 Tf 0 g) >>"
            )
        else:
            objs.append(
                f"<< /Type /Annot /Subtype /Widget /FT /Btn /T {pdf_string(name)} /V /Yes /AS /Yes "
                f"/Rect [300 {y} 314 {y + 14}] /P 4 0 R /F 4 >>"
            )
        y -= 18
    objs.append(("stream", "", content))
    write_pdf(path, objs)


def main() -> int:
    spec = FILING / "specification.pdf"
    if not spec.exists():
        print(f"{spec} missing: run antecedent pdf BIKE-1 --filing first (see this script's docstring)")
        return 1
    pages = len(PdfReader(spec).pages)
    drawings(FILING / "drawings.pdf")
    cover_sheet(
        FILING / "cover-sheet-PTO-SB-16.pdf",
        {
            "TITLE OF THE INVENTION 500 characters maxRow1": "A LUBRICANT FOR BICYCLE CHAINS",
            "DOCKET NUMBER": "BIKE-1",
            "Given Name first and middle if anyRow1": "Ada",
            "Family Name or SurnameRow1": "Example",
            "Residence City and either State or Foreign CountryRow1": "Anytown, Oregon",
            "Number of Pages": str(pages),
            "Number of Sheets": "2",
            "TOTAL FEE AMOUNT": "130.00",
        },
        ["SE", "Specification eg description of the invention", "Drawings", "No"],
    )
    print(f"drawings.pdf (2 sheets) and cover-sheet-PTO-SB-16.pdf ({pages} specification pages) in {FILING}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
