# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Ready to file? Facts about one application's filing papers, and the pipeline that judges them.

`facts` reads the filing papers in filing/ (cover-sheet-PTO-SB-16.pdf, the USPTO's fillable
provisional cover sheet; specification.pdf; drawings.pdf, if any) with pypdf, renders each page
with PDFium (pypdfium2) to measure where ink falls, and writes what it finds as XML. It makes no
judgement: prefiling.sch holds the rules (37 CFR 1.52, 1.84, 1.16) and prefiling.xpl (XProc,
XML Calabash) runs the records check, the facts and the rules for every application. Contact
details on the cover sheet (address, telephone, email) are never read.
"""

from __future__ import annotations

import re
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from antecedent import tools
from antecedent.workspace import Application, Workspace

PT_PER_CM = 72 / 2.54
COVER = "cover-sheet-PTO-SB-16.pdf"
COVER_FIELDS = {  # form field -> fact name; the address, telephone and email fields are not read
    "Number of Pages": "pages",
    "Number of Sheets": "sheets",
    "TOTAL FEE AMOUNT": "fee",
    "TITLE OF THE INVENTION 500 characters maxRow1": "title",
    "DOCKET NUMBER": "docket",
    "Given Name first and middle if anyRow1": "given-name",
    "Family Name or SurnameRow1": "family-name",
    "Residence City and either State or Foreign CountryRow1": "residence",
    "SE": "small-entity",
    "ME": "micro-entity",
    "Specification eg description of the invention": "specification-box",
    "Drawings": "drawings-box",
    "No": "no-government-interest",
    "signature": "signature",
    "DATE": "date",
    "Check or money order": "pay-check",
    "CC payment": "pay-card",
    "DA": "pay-deposit-account",
}
_INK = bytes(1 if i < 128 else 0 for i in range(256))


def ink(page, width_px: int) -> tuple[list[tuple[int, int, int]], int, int]:
    """Rows of ink on one rendered page: (y, first x, last x), y from the top, in pixels."""
    w_pt, _h_pt = page.get_size()
    bitmap = page.render(scale=width_px / w_pt, grayscale=True)
    w, h, stride = bitmap.width, bitmap.height, bitmap.stride
    data = bytes(bitmap.buffer)
    rows = []
    for y in range(h):
        line = data[y * stride : y * stride + w].translate(_INK)
        first = line.find(1)
        if first >= 0:
            rows.append((y, first, line.rfind(1)))
    return rows, w, h


def blocks(rows, gap: int):
    out: list[list[int]] = []
    for y, x0, x1 in rows:
        if out and y - out[-1][1] <= gap:
            b = out[-1]
            out[-1] = [b[0], y, min(b[2], x0), max(b[3], x1)]
        else:
            out.append([y, y, x0, x1])
    return out


def page_facts(kind: str, i: int, page, has_text: bool) -> str:
    w_pt, h_pt = page.get_size()
    px = 1224 if kind == "drawing" else 612  # 2 px/pt for drawings, 1 px/pt for text pages
    rows, w, h = ink(page, px)
    sc = w / w_pt
    attrs = {"n": i, "width-cm": round(w_pt / PT_PER_CM, 2), "height-cm": round(h_pt / PT_PER_CM, 2)}

    def attrs_xml():
        return " ".join(f"{k}={quoteattr(str(v))}" for k, v in attrs.items())

    if not rows:
        state = "unmeasured" if has_text else "blank"
        return f'<page {attrs_xml()} {state}="true"/>'
    bl = blocks(rows, gap=20 if kind == "drawing" else 6)
    body = bl
    extra = ""
    if kind == "drawing" and len(bl) >= 3:
        top, bot, body = bl[0], bl[-1], bl[1:-1]  # sheet number above, figure label below
        extra = (
            f' sheet-number-top-cm="{top[0] / sc / PT_PER_CM:.2f}"'
            f' label-bottom-cm="{(h - bot[1]) / sc / PT_PER_CM:.2f}"'
        )
    elif kind == "text" and len(bl) >= 2 and (bl[-1][3] - bl[-1][2]) / sc < 72:
        page_no, body = bl[-1], bl[:-1]  # a short line at the foot: the page number
        extra = f' page-number-bottom-cm="{(h - page_no[1]) / sc / PT_PER_CM:.2f}"'
    t = min(b[0] for b in body) / sc
    b_ = (h - max(b[1] for b in body)) / sc
    left = min(b[2] for b in body) / sc
    right = w_pt - max(b[3] for b in body) / sc
    attrs.update(
        {
            "top-cm": round(t / PT_PER_CM, 2),
            "left-cm": round(left / PT_PER_CM, 2),
            "right-cm": round(right / PT_PER_CM, 2),
            "bottom-cm": round(b_ / PT_PER_CM, 2),
        }
    )
    return f"<page {attrs_xml()}{extra}/>"


def pages(pdf: Path, kind: str) -> tuple[list[str], list[str]]:
    """Facts of every page, and the text of every page."""
    import pypdfium2 as pdfium
    from pypdf import PdfReader

    texts = [p.extract_text() or "" for p in PdfReader(pdf).pages]
    doc = pdfium.PdfDocument(str(pdf))
    try:
        facts = [page_facts(kind, i, doc[i - 1], bool(texts[i - 1].strip())) for i in range(1, len(doc) + 1)]
    finally:
        doc.close()
    return facts, texts


def facts(app: Application) -> str:
    from pypdf import PdfReader

    head = f"<filing app={quoteattr(app.id)} folder={quoteattr(str(app.dir))} st96={quoteattr(tools.uri(app.st96))}"
    missing = [f.name for f in (app.cover, app.spec_pdf) if not f.exists()]
    if missing:
        return head + f" missing={quoteattr(' '.join(missing))}/>\n"
    out = [head + ">"]
    f = PdfReader(app.cover).get_fields() or {}
    out.append(f"  <cover file={quoteattr(COVER)}>")
    for field, name in COVER_FIELDS.items():
        v = (f.get(field) or {}).get("/V")
        v = "" if v in (None, "/Off") else ("ticked" if v in ("/On", "/Yes") else str(v))
        out.append(f"    <field name={quoteattr(name)}>{escape(v)}</field>")
    out.append("  </cover>")

    spec_pages, spec_texts = pages(app.spec_pdf, "text")
    out.append(f'  <document role="specification" file="specification.pdf" pages="{len(spec_pages)}">')
    out += ["    " + p for p in spec_pages]
    out.append("  </document>")
    if app.drawings_pdf.exists():
        drw_pages, drw_texts = pages(app.drawings_pdf, "drawing")
        out.append(f'  <document role="drawings" file="drawings.pdf" pages="{len(drw_pages)}">')
        out += ["    " + p for p in drw_pages]
        out.append("  </document>")
        # Numbers printed on the drawings that the specification never mentions.
        spec_text = " ".join(spec_texts)
        for i, t in enumerate(drw_texts, 1):
            t = re.sub(r"FIG\.\s*\d+[A-Z]?", " ", t)
            t = re.sub(r"\b\d+\s*/\s*\d+\b", " ", t)  # sheet numbers like 3/13
            for num in sorted(set(re.findall(r"(?<![\w.,])(\d{2,4}[a-z]?)(?![\w.,%])", t)), key=lambda x: (len(x), x)):
                if not re.search(r"(?<![\d.,])" + re.escape(num) + r"(?![\d])", spec_text):
                    out.append(f'  <drawing-number sheet="{i}" value="{num}"/>')
    out.append("</filing>")
    return "\n".join(out) + "\n"


def run(ws: Workspace, apps: list[Application], python: str) -> str:
    ws.build.mkdir(parents=True, exist_ok=True)
    r = tools.calabash(
        "prefiling.xpl",
        workspace=tools.uri(ws.root, directory=True),
        schemas=tools.uri(tools.schemas_dir(), directory=True),
        prov=tools.uri(tools.PROV_XSD),
        ids=" ".join(a.id for a in apps),
        xmllint=tools.find("xmllint")[0],
        python=python,
    )
    return r.stdout
