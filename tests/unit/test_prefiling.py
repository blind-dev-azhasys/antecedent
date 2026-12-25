# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The pre-filing rules (prefiling.sch) on made-up facts, and the facts gathered from the
example's made-up filing papers (prefiling.py, PDFium)."""

import xml.etree.ElementTree as ET

import pytest

from antecedent import prefiling, tools
from antecedent.workspace import Workspace
from conftest import EXAMPLES, bibliographic

FACTS = """<filing app="BIKE-1" folder="{folder}" st96="{st96}">
  <cover file="cover-sheet-PTO-SB-16.pdf">
    <field name="pages">{pages}</field><field name="sheets">2</field><field name="fee">{fee}</field>
    <field name="title">A LUBRICANT FOR BICYCLE CHAINS</field><field name="docket">BIKE-1</field>
    <field name="given-name">Ada</field><field name="family-name">Example</field>
    <field name="residence">Anytown, Oregon</field><field name="small-entity">ticked</field>
    <field name="micro-entity"></field><field name="specification-box">ticked</field>
    <field name="drawings-box">ticked</field><field name="no-government-interest">ticked</field>
    <field name="signature"></field><field name="date"></field>
    <field name="pay-check"></field><field name="pay-card"></field><field name="pay-deposit-account"></field>
  </cover>
  <document role="specification" file="specification.pdf" pages="{spec}">{spec_pages}</document>
  <document role="drawings" file="drawings.pdf" pages="2">
    <page n="1" width-cm="21.59" height-cm="27.94" top-cm="3.0" left-cm="2.6" right-cm="1.6" bottom-cm="1.2"/>
    <page n="2" width-cm="21.59" height-cm="27.94" top-cm="2.0" left-cm="2.6" right-cm="1.6" bottom-cm="1.2"/>
  </document>
</filing>"""


def facts(base, pages, spec, fee):
    page = '<page n="{}" width-cm="21.59" height-cm="27.94" top-cm="2.9" left-cm="2.7" right-cm="2.8" bottom-cm="3.2"/>'
    path = base / "facts.xml"
    path.write_text(
        FACTS.format(
            folder=base / "bike-1",
            st96=tools.uri(base / "bike-1/st96/BIKE-1.xml"),
            pages=pages,
            spec=spec,
            fee=fee,
            spec_pages="".join(page.format(i) for i in range(1, spec + 1)),
        ),
        encoding="utf-8",
    )
    return tools.schematron(path, "prefiling.sch")


@pytest.mark.tools
def test_prefiling_rules(base):
    bibliographic(base)
    ok = facts(base, pages=99, spec=99, fee="310.00")  # 101 sheets: one size-fee unit
    assert any("drawings.pdf sheet 2" in e and "margin" in e for e in ok["error"]), ok
    assert len(ok["error"]) == 1
    assert any("Sign the cover sheet" in t for t in ok["todo"])
    assert any("2005" in t and "2085" in t for t in ok["todo"])
    bad = facts(base, pages=98, spec=99, fee="130.00")
    assert any("98 specification pages" in e for e in bad["error"])
    assert any("$310" in e for e in bad["error"])


@pytest.mark.tools
def test_missing_papers_are_an_error(base, tmp_path):
    path = tmp_path / "missing.xml"
    path.write_text(prefiling.facts(Workspace.load(base).app("BIKE-1")), encoding="utf-8")
    errors = tools.schematron(path, "prefiling.sch")["error"]
    assert errors and "Filing papers missing" in errors[0] and "specification.pdf" in errors[0]


def test_facts_from_the_example_papers():
    root = ET.fromstring(prefiling.facts(Workspace.load(EXAMPLES).app("BIKE-1")))
    fields = {f.get("name"): f.text or "" for f in root.iter("field")}
    assert fields["docket"] == "BIKE-1" and fields["small-entity"] == "ticked" and fields["signature"] == ""
    spec = root.find("document[@role='specification']")
    assert int(spec.get("pages")) == int(fields["pages"])
    for page in spec.iter("page"):
        assert (float(page.get("width-cm")), float(page.get("height-cm"))) == (21.59, 27.94)
        assert float(page.get("left-cm")) >= 2.45 and float(page.get("top-cm")) >= 1.95
        assert float(page.get("right-cm")) >= 1.95 and float(page.get("bottom-cm")) >= 1.95
        assert page.get("page-number-bottom-cm")  # a page number at the foot
    sheets = root.findall("document[@role='drawings']/page")
    assert len(sheets) == 2 and all(float(s.get("sheet-number-top-cm")) >= 2.5 for s in sheets)
    assert root.find("drawing-number") is None  # every numeral is in the text
