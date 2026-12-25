# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The applications that claim a provisional's date, recorded in WIPO ST.96 (pat:PatentFamily).

Each provisional's later filings (the US non-provisional, a PCT application, national or regional
applications abroad) go into filing/family.xml: a pat:PatentFamily whose priority application is
the provisional and whose members are the later filings, each an ST.96
pat:ApplicationIdentification (office, number, docket, category, filing date). bibliographic.xsl
copies the members into the bibliographic data, `antecedent check` checks them against WIPO's
schema and bibliographic.sch, `antecedent deadlines` adds their deadlines, and ids.xsl takes the
US non-provisional's number for the disclosure statement.

    antecedent family add BIKE-1 US 19/123,456 --date 2027-12-20 [--reference BIKE-1-US]
    antecedent family add BIKE-1 WO PCT/US2027/012345 --date 2027-12-20
    antecedent family add BIKE-1 EP 28123456.7 --date 2029-06-15
    antecedent family list

The office is a WIPO ST.3 code: WO for a PCT application, EP (and the other regional offices)
for regional ones, any other code for a national application. The provisional's own number and
date must be recorded first (antecedent search filed).
"""

from __future__ import annotations

import datetime
import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from antecedent import tools
from antecedent.workspace import Application, Workspace

PAT = "http://www.wipo.int/standards/XMLSchema/ST96/Patent"
COM = "http://www.wipo.int/standards/XMLSchema/ST96/Common"
NS = {"pat": PAT, "com": COM}
ET.register_namespace("pat", PAT)
ET.register_namespace("com", COM)
REGIONAL = {"EP", "EA", "AP", "OA", "GC"}  # ST.3 codes of the regional patent offices


def category(office: str) -> str:
    return "PCT" if office == "WO" else "Regional" if office in REGIONAL else "National"


def el(parent, tag: str, text: str | None = None):
    prefix, name = tag.split(":")
    e = ET.SubElement(parent, f"{{{NS[prefix]}}}{name}")
    if text is not None:
        e.text = text
    return e


def provisional(app: Application):
    ident = ET.parse(app.report).getroot().find("pat:ApplicationIdentification", NS) if app.report.exists() else None
    if ident is None or ident.find("pat:FilingDate", NS) is None:
        raise SystemExit(f"{app.id}: record the provisional's number and filing date first (antecedent search filed)")
    return ident


def add(app: Application, office: str, number: str, date: str, reference: str | None = None) -> None:
    ident = provisional(app)
    office = office.upper()
    if not re.fullmatch(r"[A-Z]{2}", office):
        raise SystemExit(f"office as a two-letter WIPO ST.3 code (US, WO, EP, JP …) expected, not {office!r}")
    try:
        day = datetime.date.fromisoformat(date)
    except ValueError:
        raise SystemExit(f"filing date as YYYY-MM-DD expected, not {date!r}") from None
    if office == "US" and not re.fullmatch(r"(1[0-9]|2[0-9])/\d{3},\d{3}", number):
        raise SystemExit(f"US non-provisional number like 19/123,456 expected, not {number!r}")
    if app.family.exists():
        fam = ET.parse(app.family).getroot()
    else:
        fam = ET.Element(f"{{{PAT}}}PatentFamily")
        el(fam, "pat:PriorityApplication").append(ident)
    for m in fam.iterfind("pat:PatentFamilyMember/pat:ApplicationIdentification", NS):
        if m.findtext("com:ApplicationNumber/com:ApplicationNumberText", "", NS) == number:
            raise SystemExit(f"{app.id}: {number} is recorded already")
    member = el(el(fam, "pat:PatentFamilyMember"), "pat:ApplicationIdentification")
    el(member, "com:IPOfficeCode", office)
    el(el(member, "com:ApplicationNumber"), "com:ApplicationNumberText", number)
    el(member, "com:ApplicantFileReference", reference or f"{app.id}-{office}")
    el(member, "pat:ApplicationFilingCategory", category(office))
    el(member, "pat:FilingDate", day.isoformat())
    ET.indent(fam)
    # Keep the new record only if it passes WIPO's schema (inside the bibliographic data).
    with tempfile.TemporaryDirectory(prefix="antecedent-family-") as t:
        new = Path(t) / "family.xml"
        ET.ElementTree(fam).write(new, encoding="UTF-8", xml_declaration=True)
        with new.open("ab") as f:
            f.write(b"\n")
        bib = Path(t) / "bibliographic.xml"
        tools.xslt(app.report, "bibliographic.xsl", bib, app_xml=tools.uri(app.st96), family_xml=tools.uri(new))
        ok, messages = tools.validate(tools.st96_xsd("BibliographicData"), bib)
        if not ok:
            raise SystemExit(f"the new family record fails WIPO's schema; {app.family} is unchanged:\n{messages}")
        app.family.parent.mkdir(parents=True, exist_ok=True)
        app.family.write_bytes(new.read_bytes())
    print(f"{app.id}: {office} {number} ({category(office)}), filed {day:%d %B %Y}, recorded in {app.family}")


def show(ws: Workspace) -> None:
    for app in ws.applications:
        if not app.family.exists():
            continue
        fam = ET.parse(app.family).getroot()
        prio = fam.find("pat:PriorityApplication/pat:ApplicationIdentification", NS)
        print(
            f"{app.id} {prio.findtext('com:ApplicationNumber/com:ApplicationNumberText', '', NS)} "
            f"filed {prio.findtext('pat:FilingDate', '', NS)}"
        )
        for m in fam.iterfind("pat:PatentFamilyMember/pat:ApplicationIdentification", NS):
            print(
                f"  {m.findtext('com:IPOfficeCode', '', NS)} "
                f"{m.findtext('com:ApplicationNumber/com:ApplicationNumberText', '', NS)} "
                f"({m.findtext('pat:ApplicationFilingCategory', '', NS)}) "
                f"filed {m.findtext('pat:FilingDate', '', NS)}"
            )
