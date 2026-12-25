# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Later filings (family.py, bibliographic.xsl, bibliographic.sch) and their deadlines (deadlines.py)."""

import datetime

import pytest

from antecedent import deadlines, tools
from conftest import bibliographic, cli


def add(base, *args):
    return cli("family", "add", "BIKE-1", *args, workspace=base)


def findings(base):
    bib = bibliographic(base)
    ok, messages = tools.validate(tools.st96_xsd("BibliographicData"), bib)
    assert ok, messages
    return tools.schematron(bib, "bibliographic.sch")


@pytest.mark.tools
def test_records_later_filings_in_st96(base):
    assert add(base, "US", "19/123,456", "--date", "2027-12-20").returncode == 0
    assert add(base, "WO", "PCT/US2027/012345", "--date", "2027-12-27").returncode == 0
    listed = cli("family", "list", workspace=base).stdout
    assert "US 19/123,456 (National) filed 2027-12-20" in listed
    assert "WO PCT/US2027/012345 (PCT) filed 2027-12-27" in listed
    assert findings(base) == {"error": [], "warning": [], "todo": []}


@pytest.mark.tools
def test_refuses_bad_input(base):
    assert add(base, "US", "123", "--date", "2027-12-20").returncode == 1
    assert add(base, "US", "19/123,456", "--date", "20 Dec 2027").returncode == 1
    assert add(base, "USA", "19/123,456", "--date", "2027-12-20").returncode == 1
    assert add(base, "US", "19/123,456", "--date", "2027-12-20").returncode == 0
    again = add(base, "US", "19/123,456", "--date", "2027-12-20")
    assert again.returncode == 1 and "recorded already" in again.stderr


@pytest.mark.tools
def test_refuses_before_the_provisional_is_recorded(base):
    report = base / "bike-1/research/search-report.xml"
    report.write_text(
        report.read_text(encoding="utf-8").replace("<pat:FilingDate>2026-12-28</pat:FilingDate>", ""), encoding="utf-8"
    )
    r = add(base, "US", "19/123,456", "--date", "2027-12-20")
    assert r.returncode == 1 and "antecedent search filed" in r.stderr


@pytest.mark.tools
def test_twelve_months(base):
    add(base, "US", "19/123,456", "--date", "2027-12-29")  # a day late; 28 December 2027 is a Tuesday
    add(base, "JP", "2028-012345", "--date", "2028-02-15")  # 14 months, no PCT
    f = findings(base)
    assert any("19/123,456" in w and "weekend or holiday" in w for w in f["warning"])
    assert any("2028-012345" in e and "more than 12 months" in e for e in f["error"])


@pytest.mark.tools
def test_national_phase_after_a_pct_application(base):
    add(base, "WO", "PCT/US2027/012345", "--date", "2027-12-20")
    add(base, "EP", "28123456.7", "--date", "2029-07-20")  # 30.7 months: in time at the EPO
    add(base, "US", "19/999,001", "--date", "2029-07-10")  # 30.4 months: warn
    add(base, "CN", "202980012345.6", "--date", "2029-08-10")  # 31.4 months: too late
    f = findings(base)
    assert not any("28123456.7" in m for m in f["error"] + f["warning"])
    assert any("19/999,001" in w and "30 months" in w for w in f["warning"])
    assert any("202980012345.6" in e and "31 months" in e for e in f["error"])


def test_business_days_and_months():
    d = datetime.date
    assert deadlines.business_day(deadlines.anniversary(d(2026, 12, 28))) == d(2027, 12, 28)
    assert deadlines.business_day(deadlines.anniversary(d(2026, 12, 25))) == d(
        2027, 12, 27
    )  # Saturday, then Christmas observed
    assert deadlines.business_day(deadlines.anniversary(d(2026, 7, 3))) == d(
        2027, 7, 6
    )  # Saturday, Sunday, 5 July observed
    assert deadlines.anniversary(d(2028, 2, 29)) == d(2029, 2, 28)
    assert deadlines.months(d(2026, 8, 31), 30) == d(2029, 2, 28)
    assert deadlines.months(d(2027, 11, 30), 3) == d(2028, 2, 29)


@pytest.mark.tools
def test_calendar_follows_the_family(base):
    from icalendar import Calendar

    def events():
        cli("deadlines", workspace=base, check=True)
        cal = Calendar.from_ical((base / "build/deadlines.ics").read_bytes())
        return {str(e["summary"]): e for e in cal.walk("VEVENT")}

    e = events()
    assert "LAST DAY: BIKE-1 non-provisional, PCT and foreign filings" in e
    assert "Target: BIKE-1 non-provisional ready for filing" in e

    add(base, "US", "19/123,456", "--date", "2027-12-20")
    add(base, "WO", "PCT/US2027/012345", "--date", "2027-12-27")
    e = events()
    done = e["Done: BIKE-1 non-provisional and PCT filed"]
    assert not done.walk("VALARM")
    assert not any(s.startswith("Target:") for s in e)
    assert e["LAST DAY: BIKE-1 PCT national phase (30 months)"].decoded("dtstart") == datetime.date(2029, 6, 28)
    assert e["LAST DAY: BIKE-1 European regional phase (31 months)"].decoded("dtstart") == datetime.date(2029, 7, 28)
    assert e["File BIKE-1 information disclosure statement (19/123,456)"].decoded("dtstart") == datetime.date(
        2028, 3, 20
    )
