# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The information disclosure statement (antecedent search ids, ids.xsl) in the USPTO's IDS XML."""

import json
import xml.etree.ElementTree as ET

import pytest

from conftest import NS, bibliographic, cli

COM = NS["com"]
PAT = NS["pat"]
pytestmark = pytest.mark.tools


def ids(base, *args):
    return cli("search", "ids", "BIKE-1", *args, workspace=base)


def parts(base):
    return sorted((base / "build/ids").glob("BIKE-1-ids-*.xml"))


def test_statement_from_the_report(base):
    cli("family", "add", "BIKE-1", "US", "19/123,456", "--date", "2027-12-20", workspace=base, check=True)
    bibliographic(base)
    r = ids(base)
    # Citation 10 (US 10,123,456) has no patentee in the report and was not fetched.
    assert r.returncode == 1
    assert "MISSING citation 10 US 10123456 : patentee or applicant" in r.stdout
    assert "valid against the USPTO's IDS schema" in r.stdout
    doc = ET.parse(parts(base)[0]).getroot()
    assert doc.findtext("us-filing-info/us-application-identification-info/doc-number") == "19/123,456"
    assert doc.findtext("us-filing-info/us-application-identification-info/date") == "20271220"
    assert doc.findtext("us-filing-info/us-first-named-inventor/name") == "Ada Example"
    ref = doc.find("us-patent-cite/us-doc-reference")
    assert [ref.findtext(t) for t in ("doc-number", "name", "kind", "date", "relevant-portion")] == [
        "4567890",
        "Oilcan",
        "A",
        "19860204",
        "col. 3, l. 12 to col. 4, l. 30",
    ]
    npl = [n.findtext("text") for n in doc.iter("us-nplcit")]
    assert len(npl) == 13 and not any("<b>" in t for t in npl)


def test_notes_when_no_us_application_is_recorded(base):
    bibliographic(base)
    r = ids(base)
    assert "no US non-provisional is recorded" in r.stdout
    assert ET.parse(parts(base)[0]).getroot().find("us-filing-info/us-application-identification-info") is None


def test_fifty_documents_a_part(base):
    """The form takes 50 US patents a statement: 55 go into two parts; publications and foreign
    documents go into their own sections."""
    report = base / "bike-1/research/search-report.xml"
    tree = ET.parse(report)
    bag = tree.getroot().find(".//pat:ReferenceCitationBag", NS)
    for c in list(bag):
        bag.remove(c)
    for db in tree.getroot().iterfind(".//pat:SearchedDatabase", NS):
        db.remove(db.find("pat:ReferenceCitationSequenceNumber", NS))
    rows = [("US", f"{9000000 + i}", "B2") for i in range(55)] + [
        ("US", "2019/0123456", "A1"),
        ("EP", "3123456", "A1"),
        ("JP", "2015123456", "A"),
    ]
    art = base / "bike-1/research/prior-art"
    for i, (office, number, kind) in enumerate(rows, start=1):
        c = ET.SubElement(
            bag,
            f"{{{PAT}}}ReferenceCitation",
            {
                f"{{{COM}}}sequenceNumber": str(i),
                f"{{{PAT}}}citedPhaseCategory": "Search",
                f"{{{PAT}}}citingPartyCategory": "Applicant",
            },
        )
        d = ET.SubElement(ET.SubElement(c, f"{{{COM}}}PatentCitation"), f"{{{COM}}}CitedPatentDocumentIdentification")
        for tag, text in (
            ("IPOfficeCode", office),
            ("DocumentNumber", number),
            ("PatentDocumentKindCode", kind),
            ("PatentDocumentDate", "2020-01-07"),
        ):
            ET.SubElement(d, f"{{{COM}}}{tag}").text = text
        (art / f"{i}-{office}{number.replace('/', '')}{kind}.json").write_text(
            json.dumps({"inventors": [f"Inventor {i} Surname{i}"], "original_assignee": "Made-up Corp"}),
            encoding="utf-8",
        )
    (art / "1-US4567890A.json").unlink()
    tree.write(report, encoding="UTF-8", xml_declaration=True)
    bibliographic(base)
    r = ids(base)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "58 of 58 citations in 2 part(s): 55 US patents, 1 US publications, 2 foreign documents" in r.stdout
    one, two = (ET.parse(p).getroot() for p in parts(base))
    assert len(one.findall("us-patent-cite/us-doc-reference")) == 50
    assert len(two.findall("us-patent-cite/us-doc-reference")) == 5
    assert one.findtext("us-pub-appl-cite/us-doc-reference/doc-number") == "20190123456"
    assert [f.findtext("country") for f in one.iter("us-foreign-doc-reference")] == ["EP", "JP"]
    assert one.findtext("us-patent-cite/us-doc-reference/name") == "Surname1"
