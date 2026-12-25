# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""filing/specification.md -> WIPO ST.96 (V10_0) ApplicationBody XML, and the ST.96
bibliographic data from the search report.

The Markdown is read literally: blocks split on blank lines, every block outside CLAIMS and
ABSTRACT numbered in order, so com:pNumber 0042 is paragraph [0042] of the specification.

    # TITLE                                   pat:InventionTitle
    ## TECHNICAL FIELD, BACKGROUND, SUMMARY   pat:TechnicalField, pat:BackgroundArt, pat:InventionSummary
    ## BRIEF DESCRIPTION OF THE DRAWINGS      pat:DrawingDescription
    ## DETAILED DESCRIPTION                   pat:EmbodimentDescription
    ## any other heading                      com:Heading and com:P directly in pat:Description
    ### heading, #### heading                 com:Heading H3, H4
    paragraph                                 com:P with com:pNumber
    ## CLAIMS: "1. A ..."                     pat:Claim, pat:ClaimNumber, pat:ClaimTypeCategory, pat:ClaimText
    "of claim 1", "of claim 1 or 2"           pat:ClaimReference com:idrefs="CLM-0001 ..."
    claim steps on lines of their own         nested pat:ClaimText, one per line
    ```fenced code```                         com:P with com:Br between lines
    | pipe | table |                          com:Table / com:IPOASISTable
    ## ABSTRACT                               pat:Abstract
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from antecedent import tools
from antecedent.workspace import Application

COM = "http://www.wipo.int/standards/XMLSchema/ST96/Common"
PAT = "http://www.wipo.int/standards/XMLSchema/ST96/Patent"
TBL = "http://www.oasis-open.org/tables/exchange/1.0"
ET.register_namespace("com", COM)
ET.register_namespace("pat", PAT)
ET.register_namespace("tbl", TBL)

SECTIONS = {  # "## " heading -> ST.96 element of pat:Description
    "TECHNICAL FIELD": "TechnicalField",
    "BACKGROUND": "BackgroundArt",
    "SUMMARY": "InventionSummary",
    "BRIEF DESCRIPTION OF THE DRAWINGS": "DrawingDescription",
    "DETAILED DESCRIPTION": "EmbodimentDescription",
}
# "claim 1", "claims 1 to 4", "claims 2 to 5 and 8 to 10", "claims 3, 5 or 7"
CLAIM_REF = re.compile(r"\bclaims?\s+\d+(?:\s*(?:,|to|through|and|or)\s*\d+)*")


def c(tag: str) -> str:
    return f"{{{COM}}}{tag}"


def p(tag: str) -> str:
    return f"{{{PAT}}}{tag}"


def sub(parent, tag, text=None, **attrs):
    el = ET.SubElement(parent, tag, dict(attrs))
    if text is not None:
        el.text = text
    return el


def ref_numbers(phrase: str) -> list[int]:
    """'claims 2 to 5 and 8 to 10' -> [2, 3, 4, 5, 8, 9, 10]"""
    toks = re.findall(r"\d+|to|through", phrase)
    out, i = [], 0
    while i < len(toks):
        a = int(toks[i])
        if i + 2 < len(toks) and toks[i + 1] in ("to", "through"):
            out += range(a, int(toks[i + 2]) + 1)
            i += 3
        else:
            out.append(a)
            i += 1
    return out


def claim_text(parent, text: str, number: int) -> list[int]:
    """ClaimText with the claim's dependency phrase wrapped in pat:ClaimReference."""
    ct = sub(parent, p("ClaimText"))
    m = CLAIM_REF.search(text[:300])
    if not m:
        ct.text = text
        return []
    refs = ref_numbers(m.group(0))
    bad = [r for r in refs if r >= number]
    if bad:
        raise ValueError(f"claim {number} refers to later or same claim(s) {bad}")
    ct.text = text[: m.start()]
    cr = sub(ct, p("ClaimReference"), m.group(0))
    cr.set(c("idrefs"), " ".join(f"CLM-{r:04d}" for r in refs))
    cr.tail = text[m.end() :]
    return refs


def add_claim(claims, block: str) -> None:
    lines = block.splitlines()
    m = re.match(r"(\d+)\.\s+(.*)", lines[0].strip())
    if not m:
        sub(claims, c("P"), " ".join(lines))
        return
    number = int(m.group(1))
    claim = sub(claims, p("Claim"))
    claim.set(c("id"), f"CLM-{number:04d}")
    sub(claim, p("ClaimNumber"), str(number))
    cat = sub(claim, p("ClaimTypeCategory"))
    refs = claim_text(claim, m.group(2).strip(), number)
    cat.text = "Dependent" if refs else "Independent"
    top = claim.find(p("ClaimText"))
    steps = [ln.strip() for ln in lines[1:] if ln.strip()]
    if steps:  # claim steps on lines of their own: one nested ClaimText each
        last = top[-1] if len(top) else None
        if last is not None:
            last.tail = (last.tail or "") + "\n"
        else:
            top.text = (top.text or "") + "\n"
        for s in steps:
            sub(top, p("ClaimText"), s).tail = "\n"


def add_table(parent, block: str, number: int) -> None:
    rows = [
        [x.strip() for x in ln.strip()[1:-1].split("|")]
        for ln in block.splitlines()
        if ln.strip().startswith("|") and ln.strip().endswith("|")
    ]
    if len(rows) >= 2 and all(set(x) <= set("-: ") for x in rows[1]):
        rows.pop(1)
    ncols = max(len(r) for r in rows)
    rows = [r + [""] * (ncols - len(r)) for r in rows]
    holder = sub(parent, c("P"))
    table = sub(sub(holder, c("Table")), c("IPOASISTable"))
    table.set(c("tableNumber"), str(number))
    group = sub(table, c("TableGroup"))
    group.set(f"{{{TBL}}}cols", str(ncols))
    for i in range(ncols):
        spec = sub(group, f"{{{TBL}}}colspec")
        spec.set(f"{{{TBL}}}colnum", str(i + 1))
        spec.set(f"{{{TBL}}}colname", f"c{i + 1}")
    for tag, part in ((c("TableHead"), rows[:1]), (c("TableBody"), rows[1:])):
        sec = sub(group, tag)
        for r in part:
            row = sub(sec, c("Row"))
            for x in r:
                sub(row, c("Entry"), x)


def add_listing(parent, block: str) -> None:
    """Fenced code: one com:P, lines kept with their indentation, separated by com:Br.
    (ST.96 V10_0 defines com:Pre with no text content, so it cannot hold a listing.)"""
    lines = [ln for ln in block.splitlines() if not ln.startswith("```")]
    para = sub(parent, c("P"))
    para.text = lines[0] if lines else ""
    for ln in lines[1:]:
        br = sub(para, c("Br"))
        br.tail = ln


def split_blocks(text: str) -> list[str]:
    """Blank lines separate blocks, except inside a ``` listing."""
    blocks, cur, inside = [], [], False
    for ln in text.splitlines():
        if ln.startswith("```"):
            inside = not inside
        if not ln.strip() and not inside:
            if cur:
                blocks.append("\n".join(cur).strip())
            cur = []
        else:
            cur.append(ln)
    if cur:
        blocks.append("\n".join(cur).strip())
    return [b for b in blocks if b]


def convert(md: str, docket: str) -> tuple[ET.ElementTree, int]:
    blocks = split_blocks(md)
    body = ET.Element(p("ApplicationBody"))
    body.set(c("languageCode"), "en")
    body.set(c("receivingOffice"), "US")
    body.set(c("st96Version"), "V10_0")
    body.set(c("documentFileName"), f"{docket}-specification.md")
    desc = sub(body, p("Description"))
    claims = abstract = None
    here, section, n, tables = desc, "", 0, 0
    for block in blocks:
        if block.startswith("```"):
            add_listing(here, block)
            continue
        if block.startswith("|") and section not in ("CLAIMS", "ABSTRACT"):
            tables += 1
            add_table(here, block, tables)
            continue
        text = " ".join(block.splitlines())
        if text.startswith("#### "):
            h = sub(here, c("Heading"), text[5:])
            h.set(c("headingLevelCode"), "H4")
        elif text.startswith("### "):
            h = sub(here, c("Heading"), text[4:])
            h.set(c("headingLevelCode"), "H3")
        elif text.startswith("## "):
            section = text[3:]
            if section == "CLAIMS":
                here = claims = sub(body, p("Claims"))
            elif section == "ABSTRACT":
                here = abstract = sub(body, p("Abstract"))
            elif section in SECTIONS:
                here = sub(desc, p(SECTIONS[section]))
            else:  # e.g. CROSS-REFERENCE TO RELATED APPLICATIONS: heading straight under Description
                here = desc
            if section not in ("CLAIMS", "ABSTRACT"):  # these two hold claims and paragraphs only
                h = sub(here, c("Heading"), section)
                h.set(c("headingLevelCode"), "H2")
        elif text.startswith("# "):
            title = ET.Element(p("InventionTitle"))
            title.text = text[2:]
            title.set(c("languageCode"), "en")
            desc.insert(0, title)
        elif section == "CLAIMS":
            add_claim(claims, block)
        elif section == "ABSTRACT":
            sub(abstract, c("P"), text)
        else:
            n += 1
            para = sub(here, c("P"), text)
            para.set(c("pNumber"), f"{n:04d}")
    indent(body)
    return ET.ElementTree(body), n


# Elements that hold only other elements. Text-bearing elements (P, Heading, ClaimText,
# Entry, ...) are never re-indented, so their text stays exactly as read.
STRUCTURE = {p(t) for t in ("ApplicationBody", "Description", "Claims", "Claim", "Abstract", *SECTIONS.values())} | {
    c(t) for t in ("Table", "IPOASISTable", "TableGroup", "TableHead", "TableBody", "Row")
}


def indent(el, level: int = 0) -> None:
    if el.tag not in STRUCTURE or not len(el):
        return
    pad = "\n" + " " * (level + 1)
    el.text = pad
    for child in el:
        indent(child, level + 1)
        child.tail = pad
    el[-1].tail = "\n" + " " * level


def build_body(app: Application) -> str:
    """Remake st96/<id>.xml from filing/specification.md; returns a line for the log."""
    if not app.spec.exists():
        if app.st96.exists():
            return f"{app.id}: no filing/specification.md; st96/{app.id}.xml is the master copy, left as it is"
        return f"{app.id}: neither filing/specification.md nor st96/{app.id}.xml exists"
    tree, n = convert(app.spec.read_text(encoding="utf-8"), app.id)
    app.st96.parent.mkdir(parents=True, exist_ok=True)
    tree.write(app.st96, encoding="UTF-8", xml_declaration=True)
    with app.st96.open("ab") as f:
        f.write(b"\n")
    claims = tree.getroot().findall(f"{p('Claims')}/{p('Claim')}")
    return f"{app.id}: {n} numbered paragraphs, {len(claims)} claims -> {app.st96.relative_to(app.dir.parent)}"


def build_bibliographic(app: Application) -> str | None:
    """Remake st96/<id>-bibliographic.xml from the search report and the ST.96 body."""
    if not (app.report.exists() and app.st96.exists()):
        return None
    tools.xslt(app.report, "bibliographic.xsl", app.bibliographic, app_xml=tools.uri(app.st96))
    return f"{app.id}: bibliographic data -> {app.bibliographic.relative_to(app.dir.parent)}"


def build(apps: list[Application], log=print) -> None:
    for app in apps:
        log(build_body(app))
        line = build_bibliographic(app)
        if line:
            log(line)
