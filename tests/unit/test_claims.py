# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Claim wording (claim-terms.xsl) and the application-body rules (application-body.sch)."""

import pytest

from antecedent import tools
from conftest import FIX

pytestmark = pytest.mark.tools


def test_listing_finds_the_planted_problems_and_nothing_else():
    out = tools.xslt(FIX / "claims-antecedent.xml", "claim-terms-list.xsl")
    assert out.splitlines() == [
        'claim 1: no antecedent for "the chain bath"',
        'claim 2: no antecedent for "the second wick"',
        "claim 3: not in the description: service record",
        'claim 5: no antecedent for "the service record"',  # claim 4, one of its parents, has none
    ]


def test_rules_warn_about_wording_without_failing():
    f = tools.schematron(FIX / "claims-antecedent.xml", "application-body.sch")
    assert f["error"] == []
    assert len(f["warning"]) == 4
    assert any('"the chain bath"' in w for w in f["warning"])


def test_rules_fail_on_numbering_and_references(tmp_path):
    bad = tmp_path / "bad.xml"
    text = (FIX / "claims-antecedent.xml").read_text(encoding="utf-8")
    text = text.replace('com:pNumber="0001"', 'com:pNumber="0002"')  # paragraphs from [0002]
    text = text.replace('com:idrefs="CLM-0003 CLM-0004"', 'com:idrefs="CLM-0009"')  # no claim 9
    text = text.replace("<pat:ClaimNumber>4</pat:ClaimNumber>", "<pat:ClaimNumber>7</pat:ClaimNumber>")
    bad.write_text(text, encoding="utf-8")
    errors = tools.schematron(bad, "application-body.sch")["error"]
    assert any("Paragraph numbers break" in e for e in errors)
    assert any("CLM-0009" in e and "not a claim" in e for e in errors)
    assert any("Claim numbers break at claim 4" in e for e in errors), errors


def test_a_reference_to_a_later_claim_fails(tmp_path):
    bad = tmp_path / "later.xml"
    text = (FIX / "claims-antecedent.xml").read_text(encoding="utf-8")
    text = text.replace(
        '<pat:ClaimReference com:idrefs="CLM-0001">claim 1</pat:ClaimReference>, wherein the cleaned',
        '<pat:ClaimReference com:idrefs="CLM-0005">claim 5</pat:ClaimReference>, wherein the cleaned',
    )
    bad.write_text(text, encoding="utf-8")
    errors = tools.schematron(bad, "application-body.sch")["error"]
    assert any("does not come before it" in e for e in errors), errors
