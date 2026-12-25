# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The application as a USPTO DOCX, built on the USPTO's own template from the ST.96 XML.

For non-provisional applications, Patent Center charges a surcharge for a specification, claims
and abstract not filed in DOCX (37 CFR 1.16(u)). This fills the USPTO's initial-filing template
(vendor/uspto) with python-docx, keeping the template's styles:
  Specification   section headers, each one the template's drop-down lists allow
  List Paragraph  numbered paragraphs [0001] ...
  Claim           the claims header, after a page break; claims numbered 1. ...
  Abstract        the abstract header, after a page break
Drawings stay a separate PDF. Then it checks the result: every font is on the USPTO's supported
list, and the words, paragraph numbers and claims are those of the ST.96 file. Patent Center
runs its own DOCX validation on upload; try it in Patent Center's training mode before filing.
Output: build/docx/<id>.docx.
"""

from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from antecedent.tools import VENDOR
from antecedent.workspace import Application, Workspace

TEMPLATE = VENDOR / "uspto" / "Initial-Filing-Template-August-2025.docx"
FONTS = VENDOR / "uspto" / "supported-fonts-March-2026.csv"
NS = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
}
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
COM, PAT = "{%s}" % NS["com"], "{%s}" % NS["pat"]
INLINE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`")
CODE_FONT = "Courier New"


def allowed_headers() -> dict[str, set[str]]:
    """The values of the template's drop-down lists, by list: what Patent Center accepts."""
    x = zipfile.ZipFile(TEMPLATE).read("word/document.xml").decode()
    out: dict[str, set[str]] = {}
    for sdt in re.findall(r"<w:sdt>.*?</w:sdt>", x, re.S):
        alias = re.search(r'<w:alias w:val="([^"]*)"', sdt)
        vals = {v.strip() for v in re.findall(r'w:listItem w:displayText="([^"]*)"', sdt) if v.strip()}
        if alias and vals:
            out.setdefault(alias.group(1), set()).update(vals)
    return out


def header_for(heading: str, allowed: set[str]) -> str | None:
    h = " ".join(heading.upper().split())
    for candidate in (h, h + " OF THE INVENTION", "BRIEF " + h + " OF THE INVENTION"):
        if candidate in allowed:
            return candidate
    return None


def add_runs(par, text: str) -> None:
    """Text with the Markdown marks a draft may use: **bold** and `code`."""
    pos = 0
    for m in INLINE.finditer(text):
        if m.start() > pos:
            par.add_run(text[pos : m.start()])
        r = par.add_run(m.group(1) or m.group(2))
        if m.group(1):
            r.bold = True
        else:
            r.font.name = CODE_FONT
        pos = m.end()
    if pos < len(text):
        par.add_run(text[pos:])


def flat(el) -> str:
    """An element's text, nested ClaimText on new lines, references as their text."""
    parts = [el.text or ""]
    for c in el:
        if c.tag == PAT + "ClaimText":
            parts.append("\n" + flat(c))
        elif c.tag == COM + "Br":
            parts.append("\n")
        else:
            parts.append(flat(c))
        parts.append(c.tail or "")
    return "".join(parts)


def build(ws: Workspace, app: Application) -> tuple[Path, ET.Element, list[str]]:
    import docx
    from docx.enum.text import WD_BREAK
    from docx.shared import Pt

    body = ET.parse(app.st96).getroot()
    allowed = allowed_headers()
    spec_allowed = allowed["Invention Title"]
    doc = docx.Document(str(TEMPLATE))
    b = doc.element.body
    for child in list(b):  # empty the template, keep its section settings
        if child.tag != W + "sectPr":
            b.remove(child)
    notes: list[str] = []

    def page_break():
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    title = " ".join(flat(body.find(".//pat:InventionTitle", NS)).split())
    doc.add_paragraph("TITLE OF THE INVENTION", style="Specification")
    doc.add_paragraph(title, style="List Paragraph")

    for el in body.find("pat:Description", NS).iter():
        if el.tag == COM + "Heading":
            text = " ".join(flat(el).split())
            if el.get(COM + "headingLevelCode") == "H2":
                h = header_for(text, spec_allowed)
                if h is None:
                    notes.append(f"heading '{text}' is not a header the template allows; written as bold text")
                    add_runs(doc.add_paragraph(style="List Paragraph"), f"**{text}**")
                else:
                    if h != text:
                        notes.append(f"heading '{text}' written as the allowed header '{h}'")
                    doc.add_paragraph(h, style="Specification")
            else:
                add_runs(doc.add_paragraph(style="List Paragraph"), f"**{text}**")
        elif el.tag == COM + "P" and el.get(COM + "pNumber"):
            text = flat(el)
            par = doc.add_paragraph(style="List Paragraph")
            par.add_run(f"[{el.get(COM + 'pNumber')}]\t")
            lines = text.split("\n")
            listing = el.find("com:Br", NS) is not None and len(lines) > 2
            for i, line in enumerate(lines):
                if i:
                    par.add_run().add_break()
                if listing and i:
                    r = par.add_run(line)
                    r.font.name = CODE_FONT
                    r.font.size = Pt(10)
                else:
                    add_runs(par, line)
        elif el.tag == COM + "P" and el.find(".//com:Table", NS) is None:  # unnumbered: a code listing
            par = doc.add_paragraph(style="List Paragraph")
            for i, line in enumerate(flat(el).rstrip("\n").split("\n")):
                if i:
                    par.add_run().add_break()
                r = par.add_run(line)
                r.font.name = CODE_FONT
                r.font.size = Pt(10)
        elif el.tag == COM + "IPOASISTable":
            rows = el.findall(".//com:Row", NS)
            cols = max(len(r.findall("com:Entry", NS)) for r in rows)
            t = doc.add_table(rows=len(rows), cols=cols)
            if "Table Grid" in [s.name for s in doc.styles]:
                t.style = doc.styles["Table Grid"]
            head_rows = el.findall(".//com:TableHead/com:Row", NS)
            for i, r in enumerate(rows):
                head = r in head_rows
                for j, e in enumerate(r.findall("com:Entry", NS)):
                    cell = t.cell(i, j).paragraphs[0]
                    add_runs(cell, f"**{flat(e)}**" if head else flat(e))

    page_break()
    doc.add_paragraph(
        "WHAT IS CLAIMED IS:" if "WHAT IS CLAIMED IS" not in allowed["Claims"] else "WHAT IS CLAIMED IS", style="Claim"
    )
    for c in body.findall("pat:Claims/pat:Claim", NS):
        num = c.findtext("pat:ClaimNumber", "", NS).strip()
        lines = flat(c.find("pat:ClaimText", NS)).split("\n")
        par = doc.add_paragraph(style="List Paragraph")
        add_runs(par, f"{num}. {lines[0].strip()}")
        for line in lines[1:]:
            if line.strip():
                par.add_run().add_break()
                add_runs(par, line.strip())

    page_break()
    doc.add_paragraph("ABSTRACT", style="Abstract")
    add_runs(doc.add_paragraph(style="List Paragraph"), " ".join(flat(body.find("pat:Abstract", NS)).split()))

    xref = [h for h in body.iter(COM + "Heading") if "CROSS-REFERENCE" in flat(h).upper()]
    if xref:
        desc = body.find("pat:Description", NS)
        text = " ".join(flat(e) for e in desc.iter(COM + "P") if e.get(COM + "pNumber") == "0001")
        if not re.search(r"\b6\d/\d{3},\d{3}\b", text):
            notes.append(
                "CROSS-REFERENCE [0001] names no provisional application: a non-provisional must "
                "claim the provisional's benefit there, by number and date (35 U.S.C. 119(e), 37 CFR 1.78)"
            )

    props = doc.core_properties  # nothing about the person who ran this
    props.author = props.last_modified_by = ""
    props.title = title
    out = ws.build / "docx" / f"{app.id}.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(out)
    return out, body, notes


def words(s: str) -> list[str]:
    return re.findall(r"[\w.,;:()\[\]%/+=<>-]+", INLINE.sub(lambda m: m.group(1) or m.group(2), s))


def check(out: Path, body: ET.Element) -> list[str]:
    """The DOCX holds the same words, paragraph numbers and claims as the ST.96 file, in fonts
    Patent Center accepts."""
    import docx

    problems = []
    with open(FONTS, encoding="utf-8-sig") as f:
        fonts_ok = {r["fontFamilyName"].strip().lower() for r in csv.DictReader(f)}
    d = docx.Document(str(out))
    # Fonts actually used: the document defaults, the styles its paragraphs use (and the styles
    # they are based on), and any font set on a run. Theme references resolve to the theme's fonts.
    root = d.styles.element
    used: set[str] = set()

    def fonts_of(el):
        for rf in el.iter(W + "rFonts"):
            for k in ("ascii", "hAnsi", "cs"):
                v = rf.get(W + k)
                if v:
                    used.add(v)
            for k in ("asciiTheme", "hAnsiTheme"):
                if rf.get(W + k):
                    used.add("+theme")

    dd = root.find(W + "docDefaults")
    if dd is not None:
        fonts_of(dd)
    names = {p.style.name for p in d.paragraphs} | {"Normal", "Default Paragraph Font"}
    for t in d.tables:
        names.add(t.style.name if t.style is not None else "Normal")
    for name in names:
        st = d.styles[name]
        while st is not None:
            fonts_of(st.element)
            st = st.base_style
    fonts_of(d.element.body)
    if "+theme" in used:
        used.discard("+theme")
        theme = zipfile.ZipFile(out).read("word/theme/theme1.xml").decode()
        used |= set(re.findall(r'<a:latin typeface="([^"]+)"', theme))
    bad = sorted(f for f in used if f.lower() not in fonts_ok)
    if bad:
        problems.append(f"fonts not on the USPTO list: {', '.join(bad)}")
    text = (
        "\n".join(p.text for p in d.paragraphs)
        + "\n"
        + "\n".join(c.text for t in d.tables for row in t.rows for c in row.cells)
    )
    want = [p.get(COM + "pNumber") for p in body.iter(COM + "P") if p.get(COM + "pNumber")]
    got = re.findall(r"^\[(\d{4})\]\t", text, re.M)
    if got != want:
        problems.append(f"paragraph numbers differ: {len(got)} in the DOCX, {len(want)} in ST.96")
    claims = len(body.findall("pat:Claims/pat:Claim", NS))
    i = text.find("WHAT IS CLAIMED IS")
    got_claims = re.findall(r"^(\d+)\. ", text[i : text.find("\nABSTRACT")], re.M)
    if [int(x) for x in got_claims] != list(range(1, claims + 1)):
        problems.append(f"claims differ: {len(got_claims)} numbered in the DOCX, {claims} in ST.96")
    skip = {PAT + "ClaimNumber", PAT + "ClaimTypeCategory"}
    block = {COM + "P", COM + "Entry", COM + "Heading", PAT + "Claim", PAT + "ClaimText", COM + "Br"}

    def text_of(el):
        if el.tag in skip:
            return ""
        out = [el.text or ""]
        for c in el:
            out.append(text_of(c))
            if c.tag in block:
                out.append(" ")
            out.append(c.tail or "")
        return "".join(out)

    parts = [
        body.find(".//pat:InventionTitle", NS),
        body.find("pat:Description", NS),
        *body.findall("pat:Claims/pat:Claim", NS),
        body.find("pat:Abstract", NS),
    ]
    src_words = words(" ".join(text_of(e) for e in parts if e is not None))
    doc_words = set(words(re.sub(r"^\[\d{4}\]\t|^\d+\. ", "", text, flags=re.M)))
    missing = [w for w in set(src_words) if w not in doc_words]
    if missing:
        problems.append(f"{len(missing)} words of the ST.96 text are missing, e.g. {sorted(missing)[:5]}")
    return problems
