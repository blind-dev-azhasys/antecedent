# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""End to end: the real `antecedent` command on a copy of examples/, step by step, from a new
application to a READY pre-filing check. The tests run in file order and share one workspace.
Each test checks what the command wrote, not only its exit code.

Set ANTECEDENT_E2E_OUTPUT to a folder to keep the outputs (PDF, DOCX, corpus, calendar, IDS)
after the run; CI uploads that folder.
"""

from __future__ import annotations

import json
import os
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

from antecedent import tools
from conftest import EXAMPLES, FIX, NS, cli

pytestmark = pytest.mark.e2e

PAT = "{%s}" % NS["pat"]


@pytest.fixture(scope="module")
def ws(tmp_path_factory) -> Path:
    root = tmp_path_factory.mktemp("workspace")
    shutil.copytree(EXAMPLES, root, dirs_exist_ok=True, ignore=shutil.ignore_patterns("build"))
    yield root
    keep = os.environ.get("ANTECEDENT_E2E_OUTPUT")
    if keep and (root / "build").exists():
        out = Path(keep)
        out.mkdir(parents=True, exist_ok=True)
        for pattern in (
            "latex/*.pdf",
            "docx/*.docx",
            "corpus/*.xml",
            "corpus/*.json",
            "deadlines.ics",
            "ids/*.xml",
            "prefiling.xml",
            "records.xml",
        ):
            for f in (root / "build").glob(pattern):
                shutil.copy(f, out / f.name)


def run(ws: Path, *args, code: int = 0) -> str:
    r = cli(*args, workspace=ws)
    assert r.returncode == code, f"antecedent {' '.join(map(str, args))} exited {r.returncode}:\n{r.stdout}\n{r.stderr}"
    return r.stdout + r.stderr


def test_init_and_build(ws):
    out = run(ws, "init", "BROKEN-1", "--title", "A pot for melting chain wax")
    assert "BROKEN-1" in out
    manifest = ET.parse(ws / "antecedent.xml").getroot()
    assert [a.get("id") for a in manifest] == ["BIKE-1", "BIKE-2", "BROKEN-1"]
    shutil.copy(FIX / "broken/specification.md", ws / "broken-1/filing/specification.md")
    out = run(ws, "build")
    for app in ("BIKE-1", "BIKE-2", "BROKEN-1"):
        assert app in out
    body = ET.parse(ws / "bike-1/st96/BIKE-1.xml").getroot()
    assert body.tag == PAT + "ApplicationBody"
    assert len(body.findall("pat:Claims/pat:Claim", NS)) == 6
    ok, messages = tools.validate(
        tools.st96_xsd("ApplicationBody"), ws / "bike-1/st96/BIKE-1.xml", ws / "broken-1/st96/BROKEN-1.xml"
    )
    assert ok, messages


def test_check_passes(ws):
    run(ws, "check", "--no-build", "BIKE-1", "BIKE-2")
    suites = ET.parse(ws / "build/records.xml").getroot()
    cases = list(suites.iter("testcase"))
    assert {c.get("classname") for c in cases} == {"BIKE-1", "BIKE-2"}
    assert not [c for c in cases if c.find("failure") is not None]
    bike1 = [c for c in cases if c.get("classname") == "BIKE-1"]
    assert len(bike1) == 4 and not [c for c in bike1 if c.find("skipped") is not None]


def test_claims_flags_the_broken_application_only(ws):
    clean = run(ws, "claims", "BIKE-1", "BIKE-2")
    assert clean.count("no findings") == 2
    broken = run(ws, "claims", "BROKEN-1", code=1)
    assert 'no antecedent for "the thermostat keeps", "the wax"' in broken
    assert 'claim 2: no antecedent for "the second heater"' in broken
    assert "claim 3: not in the description: drain valve" in broken


def test_bibliographic(ws):
    bib = ws / "bike-1/st96/BIKE-1-bibliographic.xml"
    ok, messages = tools.validate(tools.st96_xsd("BibliographicData"), bib)
    assert ok, messages
    root = ET.parse(bib).getroot()
    text = " ".join(root.itertext())
    assert "63/900,001" in text and "2026-12-28" in text and "A LUBRICANT FOR BICYCLE CHAINS" in text
    assert tools.schematron(bib, "bibliographic.sch")["error"] == []


def test_corpus(ws):
    out = run(ws, "corpus", "--no-check", "BIKE-1", "BIKE-2")
    assert "multiple-dependent [4->2]" in out
    corpus = ws / "build/corpus"
    xml = ET.parse(corpus / "patents.xml").getroot()
    assert xml.get("count") == "2"
    assert [a.get("id") for a in xml.iter("application")] == ["BIKE-1", "BIKE-2"]
    assert xml.findtext("application[@id='BIKE-1']/title") == "A LUBRICANT FOR BICYCLE CHAINS"
    data = json.loads((corpus / "patents.json").read_text(encoding="utf-8"))
    assert [(p["id"], p["claim_count"]) for p in data["patents"]] == [("BIKE-1", 6), ("BIKE-2", 2)]
    assert data["patents"][1]["title"] == "A BRUSH FOR CLEANING BICYCLE CHAINS"
    digest = ET.parse(corpus / "digest.xml").getroot()
    bike1 = digest.find("application[@id='BIKE-1']")
    assert bike1.get("claims") == "6"
    assert bike1.find("prior-art").get("filed") == "63/900,001"


def test_basex_query(ws):
    out = run(
        ws,
        "query",
        "string-join(for $c in db:get('antecedent','bodies')//pat:Claim"
        "[.//pat:ClaimReference[count(tokenize(@com:idrefs)) gt 1]] return string($c/pat:ClaimNumber), ',')",
    )
    assert out.strip().splitlines()[-1] == "4"


def test_pdf(ws):
    if not tools.available("xelatex"):
        pytest.skip("xelatex is not installed (TeX Live with XeLaTeX: texlive-xetex on Debian and Ubuntu)")
    out = run(ws, "pdf", "BIKE-1")
    assert "missing characters 0" in out
    from pypdf import PdfReader

    reader = PdfReader(ws / "build/latex/BIKE-1.pdf")
    text = "\n".join(p.extract_text() for p in reader.pages)
    assert "A LUBRICANT FOR BICYCLE CHAINS" in text
    assert "[0001]" in text and "drip_interval_km" in text
    assert "1. A chain lubricant comprising a paraffin wax" in text
    assert "of claim 2 or 3" in text
    assert round(float(reader.pages[0].mediabox.width)) == 612  # US letter


def test_docx(ws):
    out = run(ws, "docx", "BIKE-1")
    assert "checked" in out
    from docx import Document

    path = ws / "build/docx/BIKE-1.docx"
    doc = Document(path)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "A LUBRICANT FOR BICYCLE CHAINS" in text and "SUMMARY OF THE INVENTION" in text
    assert "of claim 2 or 3" in text
    assert doc.core_properties.author == ""
    with zipfile.ZipFile(path) as z:
        assert "docProps/custom.xml" not in z.namelist()


def test_search_with_a_recorded_source(ws):
    report = ws / "bike-1/research/search-report.xml"
    before = len(ET.parse(report).getroot().findall(".//pat:ReferenceCitation", NS))
    out = run(
        ws,
        "search",
        "run",
        "BIKE-1",
        "openalex",
        "chain lubricant wear",
        "--replay",
        EXAMPLES / "recorded/openalex-chain-lubricant.json",
    )
    assert "42 found" in out
    root = ET.parse(report).getroot()
    cites = root.findall(".//pat:ReferenceCitation", NS)
    assert len(cites) == before + 2
    assert "Wear of bicycle roller chains" in "".join(cites[-2].itertext())
    assert root.findall(".//pat:SearchedDatabase", NS)[-1].findtext("pat:DatabaseName", namespaces=NS) == "OpenAlex"
    # The guard: wording from the specification is refused, and nothing is recorded.
    refused = cli(
        "search",
        "run",
        "BIKE-1",
        "openalex",
        "carrier solvent carries the wax into the chain",
        "--replay",
        EXAMPLES / "recorded/openalex-chain-lubricant.json",
        workspace=ws,
    )
    assert refused.returncode == 1 and "wording from the application" in refused.stderr
    assert len(ET.parse(report).getroot().findall(".//pat:ReferenceCitation", NS)) == before + 2


def test_fetch_and_assess(ws):
    run(ws, "search", "fetch", "BIKE-1", "--all", "--replay", EXAMPLES / "recorded/prior-art")
    art = sorted(p.name for p in (ws / "bike-1/research/prior-art").glob("*.json"))
    assert art == ["1-US9876543B2.json", "2-EP3456789A1.json", "3-US20200123456A1.json"]
    run(ws, "search", "assess", "BIKE-1", EXAMPLES / "recorded/assessment-BIKE-1.xml")
    root = ET.parse(ws / "bike-1/research/search-report.xml").getroot()
    first = root.find(".//pat:ReferenceCitation[@com:sequenceNumber='1']", NS)
    assert first.findtext(".//pat:DocumentRelevance/pat:CitationCategoryCode", namespaces=NS) == "A"
    assert "Background only" in "".join(first.itertext())
    ok, messages = tools.validate(tools.st96_xsd("SearchReport"), ws / "bike-1/research/search-report.xml")
    assert ok, messages


def test_family(ws):
    run(ws, "family", "add", "BIKE-1", "US", "19/900,001", "--date", "2027-12-20")
    run(ws, "family", "add", "BIKE-1", "WO", "PCT/US2027/090001", "--date", "2027-12-27")
    listed = run(ws, "family", "list")
    assert "US 19/900,001 (National) filed 2027-12-20" in listed
    family = ET.parse(ws / "bike-1/filing/family.xml").getroot()
    assert family.tag == PAT + "PatentFamily" and len(family.findall("pat:PatentFamilyMember", NS)) == 2
    # The family goes into the bibliographic data, which WIPO's schema and the rules check.
    run(ws, "build", "BIKE-1")
    bib = ws / "bike-1/st96/BIKE-1-bibliographic.xml"
    ok, messages = tools.validate(tools.st96_xsd("BibliographicData"), bib)
    assert ok, messages
    assert "PCT/US2027/090001" in " ".join(ET.parse(bib).getroot().itertext())
    assert tools.schematron(bib, "bibliographic.sch")["error"] == []


def test_ids(ws):
    out = cli("search", "ids", "BIKE-1", workspace=ws)  # exits 1 while a citation lacks a detail
    assert "valid against the USPTO's IDS schema" in out.stdout, out.stdout + out.stderr
    parts = sorted((ws / "build/ids").glob("BIKE-1-ids-*.xml"))
    assert parts
    ok, messages = tools.validate(tools.IDS_XSD, *parts)
    assert ok, messages
    doc = ET.parse(parts[0]).getroot()
    assert doc.findtext("us-filing-info/us-application-identification-info/doc-number") == "19/900,001"
    patents = [r.findtext("doc-number") for r in doc.iterfind("us-patent-cite/us-doc-reference")]
    assert patents == ["9876543"]
    assert [r.findtext("doc-number") for r in doc.iterfind("us-pub-appl-cite/us-doc-reference")] == ["20200123456"]
    assert [r.findtext("country") for r in doc.iter("us-foreign-doc-reference")] == ["EP"]
    npl = [n.findtext("text") for n in doc.iter("us-nplcit")]
    assert any("Wear of bicycle roller chains" in t for t in npl)


def test_deadlines(ws):
    from icalendar import Calendar

    out = run(ws, "deadlines")
    assert "BIKE-1 63/900,001" in out
    cal = Calendar.from_ical((ws / "build/deadlines.ics").read_bytes())
    events = {str(e["summary"]): e for e in cal.walk("VEVENT")}
    assert "Done: BIKE-1 non-provisional and PCT filed" in events
    national = events["LAST DAY: BIKE-1 PCT national phase (30 months)"]
    assert str(national.decoded("dtstart")) == "2029-06-28"
    assert all(str(e["uid"]).endswith("@deadlines.antecedent") for e in events.values())


def test_prefiling_ready(ws):
    out = run(ws, "prefiling", "BIKE-1")
    assert "BIKE-1  READY" in out and "NOT READY" not in out
    assert "fee code 2005 ($130)" in out
    result = ET.parse(ws / "build/prefiling.xml").getroot()
    assert result.find(".//application[@id='BIKE-1']") is not None or "BIKE-1" in ET.tostring(result, "unicode")
    not_ready = cli("prefiling", "BIKE-2", workspace=ws)
    assert not_ready.returncode == 1 and "Filing papers missing" in not_ready.stdout


def test_master_switch(ws):
    out = run(ws, "master", "BIKE-1")
    assert "master copy" in out
    assert (ws / "bike-1/filing/specification-as-filed.md").exists()
    assert not (ws / "bike-1/filing/specification.md").exists()
    # The ST.96 file is kept as it is from now on; the records still pass.
    run(ws, "check", "BIKE-1")
