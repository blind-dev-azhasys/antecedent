# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Prior-art searches (search.py): the confidentiality guards, and searches with the sources
replaced by fakes. Nothing is sent anywhere."""

import json
import sys
import types
import xml.etree.ElementTree as ET

import pytest

from antecedent import search
from antecedent.workspace import Application
from conftest import NS, application, cli


def draft(tmp_path, text: str) -> Application:
    app = Application("T-1", tmp_path / "t-1")
    app.spec.parent.mkdir(parents=True)
    app.spec.write_text(text, encoding="utf-8")
    return app


def test_queries_are_keywords_never_draft_text(tmp_path):
    app = draft(tmp_path, "The lubricant is applied to the chain by a split tube that holds a felt wick.")
    search.guard_query("chain lubricant felt wick", app)
    with pytest.raises(SystemExit, match="wording from the application"):
        search.guard_query("chain applied to the chain by a split tube", app)
    with pytest.raises(SystemExit, match="at most 12 words"):
        search.guard_query(" ".join(["word"] * 13), app)
    with pytest.raises(SystemExit, match="120 characters"):
        search.guard_query("x" * 121, app)


def test_wording_is_caught_whatever_the_case_and_punctuation(tmp_path):
    app = draft(tmp_path, "A felt wick draws the chain lubricant from the reservoir.")
    with pytest.raises(SystemExit, match="wording from the application"):
        search.guard_query("Felt-wick DRAWS the chain, lubricant", app)


def test_queries_checked_against_the_xml_and_the_source_as_filed(tmp_path):
    app = Application("T-1", tmp_path / "t-1")
    app.st96.parent.mkdir(parents=True)
    app.st96.write_text("<p>A chain is cleaned and kept in a chain bath.</p>", encoding="utf-8")
    with pytest.raises(SystemExit, match="wording from the application"):
        search.guard_query("cleaned and kept in a chain bath", app)
    app.spec_as_filed.parent.mkdir(parents=True)
    app.spec_as_filed.write_text("The pot melts the wax at seventy degrees.", encoding="utf-8")
    with pytest.raises(SystemExit, match="wording from the application"):
        search.guard_query("melts the wax at seventy degrees", app)


@pytest.mark.tools
def test_searches_wait_for_the_filing(base):
    report = application(base).report
    report.write_text(
        report.read_text(encoding="utf-8")
        .replace("<pat:FilingDate>2026-12-28</pat:FilingDate>", "")
        .replace("63/000,001", "not yet filed"),
        encoding="utf-8",
    )
    r = cli("search", "run", "BIKE-1", "google-patents", "chain lubricant", workspace=base)
    assert r.returncode == 1 and "--before-filing" in r.stderr
    r = cli("search", "fetch", "BIKE-1", "1", workspace=base)
    assert r.returncode == 1 and "not filed yet" in r.stderr
    r = cli("search", "filed", "BIKE-1", "63000001", "--date", "2026-12-28", workspace=base)
    assert r.returncode == 1 and "63/123,456" in r.stderr
    r = cli("search", "filed", "BIKE-1", "63/000,001", "--date", "28 December 2026", workspace=base)
    assert r.returncode == 1 and "YYYY-MM-DD" in r.stderr


@pytest.mark.tools
def test_run_with_a_fake_google_patents(base, monkeypatch):
    async def fake(query, cpc, npl, limit):
        assert (query, cpc, npl) == ("chain oiler", ["B62J 31/00"], True)
        return {
            "database": "Google Patents (with Google Scholar)",
            "system": "fake",
            "total": 2,
            "request": "fake://",
            "results": [
                {
                    "result_type": "patent",
                    "publication_number": "US4567890A",
                    "publication_date": "1986-02-04",
                    "title": "Chain oiler with a felt pad (made up)",
                    "detail_url": "https://patents.example.invalid/1",
                },
                {
                    "result_type": "patent",
                    "publication_number": "DE1234567C1",
                    "publication_date": "2001-05-17",
                    "title": "Kettenoeler (made up)",
                    "detail_url": "https://patents.example.invalid/2",
                },
            ],
        }

    monkeypatch.setattr(search, "google_patents", fake)
    app = application(base)
    raw = search.run(app, "google-patents", "chain oiler", ["B62J 31/00"], npl=True)
    assert json.loads(raw.read_text(encoding="utf-8"))["query"] == "chain oiler"
    root = ET.parse(app.report).getroot()
    cites = root.findall(".//pat:ReferenceCitation", NS)
    assert len(cites) == 16  # US 4567890 A was cited already; DE 1234567 C1 is new
    new = cites[-1]
    assert new.get("{%s}sequenceNumber" % NS["com"]) == "16"
    assert new.findtext(".//com:IPOfficeCode", namespaces=NS) == "DE"
    last = root.findall(".//pat:SearchedDatabase", NS)[-1]
    assert last.findtext("pat:ReferenceCitationSequenceNumber", namespaces=NS) == "1 16"
    assert root.find(".//pat:ReferenceCitation[@com:sequenceNumber='1']/pat:DocumentRelevanceBag", NS) is not None


@pytest.mark.tools
def test_run_with_a_fake_openalex(base, monkeypatch):
    class Results(list):
        meta = {"count": 7}

    class Works:
        def search(self, q):
            assert q == "chain wear"
            return self

        def get(self, per_page):
            return Results(
                [
                    {
                        "id": "https://openalex.example.invalid/W9",
                        "doi": None,
                        "display_name": "Chain wear in the rain (made up)",
                        "publication_date": "2020-01-01",
                        "authorships": [{"author": {"display_name": "Pat Example"}}],
                        "primary_location": {"source": {"display_name": "Made-up Letters"}},
                        "biblio": {"volume": "1", "issue": None, "first_page": "5", "last_page": "9"},
                    }
                ]
            )

    fake = types.ModuleType("pyalex")
    fake.Works = Works
    fake.config = types.SimpleNamespace(api_key=None)
    monkeypatch.setitem(sys.modules, "pyalex", fake)
    app = application(base)
    search.run(app, "openalex", "chain wear", [])
    texts = [t.text for t in ET.parse(app.report).getroot().iter("{%s}NPLCitationText" % NS["com"])]
    assert texts[-1] == (
        "Pat Example. Chain wear in the rain (made up). Made-up Letters, vol. 1, p. 5-9. "
        "2020-01-01. https://openalex.example.invalid/W9"
    )


@pytest.mark.tools
def test_fetch_with_a_fake_google_patents(base, monkeypatch):
    class Doc:
        def model_dump(self, mode):
            return {
                "patent_number": "US10123456B2",
                "inventors": ["Jo Example"],
                "grant_date": "2018-11-13",
                "description_markdown": "Full text.",
                "secret_field": "dropped",
            }

    async def fetch(number):
        assert number == "US10123456B2"
        return Doc()

    api = types.SimpleNamespace(fetch=fetch)
    monkeypatch.setitem(sys.modules, "patent_client_agents", types.ModuleType("patent_client_agents"))
    monkeypatch.setitem(sys.modules, "patent_client_agents.google_patents", types.SimpleNamespace(api=api))
    app = application(base)
    search.fetch(app, ["10"])
    saved = json.loads((app.prior_art / "10-US10123456B2.json").read_text(encoding="utf-8"))
    assert saved["inventors"] == ["Jo Example"] and saved["description"] == "Full text."
    assert "secret_field" not in saved
    with pytest.raises(SystemExit, match="not patent citations"):
        search.fetch(app, ["2"])


@pytest.mark.tools
def test_a_report_that_breaks_the_rules_is_not_kept(base, tmp_path):
    app = application(base)
    before = app.report.read_text(encoding="utf-8")
    bad = tmp_path / "assessment.xml"
    bad.write_text(
        f"""<pat:ReferenceCitationBag xmlns:pat="{NS["pat"]}" xmlns:com="{NS["com"]}">
  <pat:ReferenceCitation com:sequenceNumber="2">
    <pat:DocumentRelevanceBag><pat:DocumentRelevance>
      <pat:CitationCategoryCode>X</pat:CitationCategoryCode>
    </pat:DocumentRelevance></pat:DocumentRelevanceBag>
  </pat:ReferenceCitation>
</pat:ReferenceCitationBag>""",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="must name the claims"):
        search.assess(app, bad)
    assert app.report.read_text(encoding="utf-8") == before
