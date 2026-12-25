# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Filing deadlines as an iCalendar file (RFC 5545), from the ST.96 bibliographic data.

For every application whose provisional number and filing date are recorded (antecedent search
filed … --date), writes to build/deadlines.ics:
  - the last day to file the non-provisional application, and any PCT or foreign applications,
    claiming the provisional's date: 12 months after filing (35 U.S.C. 119(e), Paris Convention
    Art. 4C), moved to the next business day when it falls on a Saturday, Sunday or federal
    holiday in the District of Columbia (35 U.S.C. 21(b)); reminders 90, 60, 30, 14, 7 and 1 days
    before;
  - a target four weeks earlier, so the attorney has time;
  - recording an assignment in the USPTO's Assignment Center, within three months of signing it
    (35 U.S.C. 261).
Once later filings are recorded (antecedent family, ST.96 pat:PatentFamily):
  - the 12-month events say what is done and what is still due, and lose their reminders when
    nothing is;
  - a PCT application adds the national phase (30 months from the provisional; PCT Art. 22, 39;
    35 U.S.C. 371(b)) and the EPO's regional phase (31 months; EPC Rule 159). Offices move a
    deadline on their own closed days, so check each office's day;
  - a US non-provisional adds the information disclosure statement: within three months of its
    filing date, or before the first Office action if that is later, it needs no fee or statement
    (37 CFR 1.97(b)).
Open the file in any calendar app; importing it again updates the same events (stable UIDs).
These dates are computed, not legal advice: confirm every deadline with your attorney.
"""

from __future__ import annotations

import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

from antecedent.workspace import Workspace

NS = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
}
UID_DOMAIN = "deadlines.antecedent"


def anniversary(d: datetime.date) -> datetime.date:
    try:
        return d.replace(year=d.year + 1)
    except ValueError:  # filed on 29 February: take 28 February, the earlier day
        return d.replace(year=d.year + 1, day=28)


def business_day(d: datetime.date) -> datetime.date:
    """35 U.S.C. 21(b): a deadline on a weekend or DC federal holiday moves to the next business day."""
    import holidays

    closed = holidays.US(subdiv="DC", years=range(d.year, d.year + 2))
    while d.weekday() >= 5 or d in closed:
        d += datetime.timedelta(days=1)
    return d


def months(d: datetime.date, n: int) -> datetime.date:
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    for day in (d.day, 30, 29, 28):  # the last day of a shorter month
        try:
            return d.replace(year=y, month=m, day=day)
        except ValueError:
            pass
    raise AssertionError("unreachable")


def family(r: ET.Element) -> list[tuple[str, str, str, datetime.date]]:
    """Later filings from the bibliographic data: (office, number, category, date)."""
    out = []
    for m in r.iterfind("pat:PatentFamily/pat:PatentFamilyMember/pat:ApplicationIdentification", NS):
        out.append(
            (
                m.findtext("com:IPOfficeCode", "", NS),
                m.findtext("com:ApplicationNumber/com:ApplicationNumberText", "", NS),
                m.findtext("pat:ApplicationFilingCategory", "", NS),
                datetime.date.fromisoformat(m.findtext("pat:FilingDate", "", NS)),
            )
        )
    return out


def event(uid, day, summary, description, alarms=()):
    from icalendar import Alarm, Event

    e = Event()
    e.add("uid", uid)
    e.add("dtstamp", datetime.datetime.now(datetime.UTC))
    e.add("dtstart", day)
    e.add("dtend", day + datetime.timedelta(days=1))
    e.add("summary", summary)
    e.add("description", description)
    e.add("transp", "TRANSPARENT")
    for days in alarms:
        a = Alarm()
        a.add("action", "DISPLAY")
        a.add("description", f"{summary} in {days} day{'s' if days != 1 else ''}")
        a.add("trigger", datetime.timedelta(days=-days))
        e.add_component(a)
    return e


def calendar(ws: Workspace, log=print) -> Path:
    from icalendar import Calendar

    cal = Calendar()
    cal.add("prodid", "-//Antecedent//deadlines//EN")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", "Patent deadlines")
    filed = []
    for app in ws.applications:
        if not app.bibliographic.exists():
            log(f"{app.id}: no bibliographic data (no search report yet), no deadlines")
            continue
        r = ET.parse(app.bibliographic).getroot()
        ident = r.find("pat:ApplicationIdentification", NS)
        number = ident.findtext("com:ApplicationNumber/com:ApplicationNumberText", "", NS)
        date = ident.findtext("pat:FilingDate", "", NS)
        docket = ident.findtext("com:ApplicantFileReference", "", NS) or app.id
        if number == "not yet filed" or not date:
            log(f"{app.id}: not filed yet, no deadlines")
            continue
        filing = datetime.date.fromisoformat(date)
        due = business_day(anniversary(filing))
        title = " ".join((r.findtext(".//pat:InventionTitle", "", NS)).split())
        what = f"{app.id}, US provisional application {number}, filed {filing:%d %B %Y}: {title}"
        later = family(r)
        grace = due + datetime.timedelta(days=4)
        us = [f for f in later if f[0] == "US" and f[2] == "National" and f[3] <= grace]
        pct = [f for f in later if f[2] == "PCT" and f[3] <= grace]
        done = "; ".join(f"{o} {n} filed {d:%d %B %Y}" for o, n, c, d in us + pct)
        if us and pct:
            summary, alarms = f"Done: {app.id} non-provisional and PCT filed", ()
        elif us:
            summary, alarms = (
                f"LAST DAY: {app.id} PCT and foreign filings (non-provisional filed)",
                (90, 60, 30, 14, 7, 1),
            )
        elif pct:
            summary, alarms = f"LAST DAY: {app.id} foreign filings outside the PCT (PCT filed)", (30, 7)
        else:
            summary, alarms = f"LAST DAY: {app.id} non-provisional, PCT and foreign filings", (90, 60, 30, 14, 7, 1)
        cal.add_component(
            event(
                f"{docket}-nonprovisional@{UID_DOMAIN}",
                due,
                summary,
                f"{what}\n\nLast day to file the US non-provisional application, and any PCT or foreign "
                f"applications, claiming this provisional's filing date: 12 months after {filing:%d %B %Y} "
                f"(35 U.S.C. 119(e); Paris Convention Art. 4C), moved to the next business day if needed "
                f"(35 U.S.C. 21(b)). The provisional itself expires then and is never examined. Missing the "
                f"date unintentionally may be cured within a further 2 months by petition and fee "
                f"(37 CFR 1.78(b), 1.452); do not rely on it." + (f"\n\nRecorded so far: {done}." if done else ""),
                alarms=alarms,
            )
        )
        if not (us or pct):
            cal.add_component(
                event(
                    f"{docket}-target@{UID_DOMAIN}",
                    due - datetime.timedelta(weeks=4),
                    f"Target: {app.id} non-provisional ready for filing",
                    f"{what}\n\nFour weeks before the last day ({due:%d %B %Y}): the non-provisional "
                    f"(USPTO DOCX), the claims reworked with the attorney, and any PCT filing should be ready.",
                    alarms=(30, 7),
                )
            )
        for _o, n, _c, d in pct:
            entered = [f for f in later if f[2] != "PCT" and f[3] > grace]
            have = "; ".join(f"{eo} {en} entered {ed:%d %B %Y}" for eo, en, _ec, ed in entered)
            cal.add_component(
                event(
                    f"{docket}-national-phase@{UID_DOMAIN}",
                    months(filing, 30),
                    f"LAST DAY: {app.id} PCT national phase (30 months)",
                    f"{what}\n\nPCT application {n}, filed {d:%d %B %Y}: last day to enter the national phase "
                    f"at the USPTO and most offices, 30 months from the provisional (PCT Art. 22, 39; "
                    f"35 U.S.C. 371(b)). An office may move a deadline that falls on a day it is closed."
                    + (f"\n\nEntered so far: {have}." if have else ""),
                    alarms=(120, 90, 60, 30, 14, 7, 1),
                )
            )
            cal.add_component(
                event(
                    f"{docket}-regional-phase-ep@{UID_DOMAIN}",
                    months(filing, 31),
                    f"LAST DAY: {app.id} European regional phase (31 months)",
                    f"{what}\n\nPCT application {n}: last day to enter the regional phase at the European "
                    f"Patent Office, 31 months from the provisional (EPC Rule 159(1)).",
                    alarms=(60, 30, 7),
                )
            )
        for _o, n, _c, d in [f for f in later if f[0] == "US" and f[2] == "National"]:
            cal.add_component(
                event(
                    f"{docket}-ids-{n.replace('/', '-').replace(',', '')}@{UID_DOMAIN}",
                    months(d, 3),
                    f"File {app.id} information disclosure statement ({n})",
                    f"{what}\n\nUS application {n}, filed {d:%d %B %Y}: file the information disclosure "
                    f"statement (antecedent search ids, from the search report) by this day, or before the "
                    f"first Office action if that comes later; then it needs no fee or statement "
                    f"(37 CFR 1.97(b)). Prior art found later still has to be disclosed (37 CFR 1.56).",
                    alarms=(30, 7),
                )
            )
        cal.add_component(
            event(
                f"{docket}-assignment@{UID_DOMAIN}",
                filing + datetime.timedelta(days=7),
                f"Record {app.id} assignment in USPTO Assignment Center",
                f"{what}\n\nIf the application is assigned, sign the assignment (with the application "
                f"number filled in) and record it in the USPTO's Assignment Center. Record within three "
                f"months of signing, or it is void against a later purchaser without notice "
                f"(35 U.S.C. 261).",
                alarms=(1,),
            )
        )
        filed.append((app.id, number, filing, due))
    out = ws.build / "deadlines.ics"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(cal.to_ical())
    Calendar.from_ical(out.read_bytes())  # reads back as valid iCalendar
    for app_id, number, filing, due in filed:
        log(f"{app_id} {number}: filed {filing:%d %b %Y}; last day for the non-provisional {due:%a %d %b %Y}")
    log(f"{len(filed)} filed application(s); calendar written to {out}")
    return out
