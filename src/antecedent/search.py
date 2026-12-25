# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Prior-art searches recorded in WIPO ST.96 search reports (research/search-report.xml).

    antecedent search init BIKE-1 --cpc "B62J 31/00" [--given-name Ada --family-name Example]
    antecedent search filed BIKE-1 63/123,456 --date 2026-12-28
    antecedent search run BIKE-1 google-patents "chain wax lubricant" [--cpc …] [--npl] [--limit 20]
    antecedent search run BIKE-1 openalex "chain lubricant" [--limit 20]
    antecedent search fetch BIKE-1 3 7 [--all]          full text of cited patents, for claim charts
    antecedent search assess BIKE-1 assessment.xml     record X/Y/A, passages and claims (ST.96)
    antecedent search ids BIKE-1 [--application 19/123,456]   disclosure statement, USPTO IDS XML

Searches use established libraries (patent-client-agents for Google Patents, pyalex for
OpenAlex; install with `pip install 'antecedent[search]'`). The raw answer is kept as JSON in
research/raw/; search-report.xsl (Saxon-HE) writes it into the report, which is kept only if it
still passes WIPO's schema and search-report.sch. `--replay FILE` records a saved answer instead
of asking the server (for tests and offline work).

Confidentiality. Every query goes to an outside server, and an unfiled application's text must
never leave the machine. So `run` and `fetch` refuse until `filed` has recorded the application
number (unless --before-filing is given), and `run` always refuses a query longer than 12 words
or 120 characters, and a query that repeats five words in a row from the application: its
Markdown source, the source as filed, or its ST.96 text. `fetch` sends only the cited
documents' public numbers.
"""

from __future__ import annotations

import asyncio
import datetime
import json
import os
import re
import shutil
import xml.etree.ElementTree as ET
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from antecedent import tools
from antecedent.workspace import Application, Workspace

NS = tools.NS
NOT_FILED = "not yet filed"
MAX_WORDS, MAX_CHARS, RUN = 12, 120, 5


class Refused(SystemExit):
    """A request that would send something it must not, or that cannot be made yet."""


def _version(dist: str) -> str:
    try:
        return version(dist)
    except PackageNotFoundError:
        return "unknown version"


def check_report(report: Path) -> list[str]:
    """Errors of a search report: WIPO's schema, then search-report.sch."""
    ok, messages = tools.validate(tools.st96_xsd("SearchReport"), report)
    if not ok:
        return [f"WIPO's schema: {messages.strip()}"]
    return tools.schematron(report, "search-report.sch")["error"]


def replace_checked(report: Path, new: Path) -> None:
    """Keep the new report only if it passes the checks."""
    errors = check_report(new)
    if errors:
        raise SystemExit(
            f"the new report failed its checks; {report} is unchanged (rejected copy: {new}):\n  " + "\n  ".join(errors)
        )
    shutil.move(new, report)


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def application_text(app: Application) -> str:
    """Everything the application says: its Markdown source, the source as filed and its ST.96
    text, whichever exist."""
    parts = [f.read_text(encoding="utf-8") for f in (app.spec, app.spec_as_filed) if f.exists()]
    if app.st96.exists():
        parts.append(re.sub(r"<[^>]+>", " ", app.st96.read_text(encoding="utf-8")))
    return "\n".join(parts)


def guard_query(query: str, app: Application) -> None:
    """Refuse a query that is more than a few keywords, or that repeats the application's own
    wording (five words in a row)."""
    w = words(query)
    if len(w) > MAX_WORDS or len(query) > MAX_CHARS:
        raise Refused(
            f"refused: a query is a few keywords (at most {MAX_WORDS} words, "
            f"{MAX_CHARS} characters), never text from a draft"
        )
    spec_words = words(application_text(app))
    runs = {" ".join(spec_words[i : i + RUN]) for i in range(len(spec_words) - RUN + 1)}
    for i in range(len(w) - RUN + 1):
        if " ".join(w[i : i + RUN]) in runs:
            raise Refused(f"refused: '{' '.join(w[i : i + RUN])}' is wording from the application")


def saxon_report(app: Application, *args: str) -> None:
    tmp = app.report.with_suffix(".new.xml")
    tools.saxon(*args, f"-xsl:{tools.XML / 'search-report.xsl'}", f"-o:{tmp}")
    replace_checked(app.report, tmp)


def cover_names(app: Application) -> tuple[str, str, str]:
    """(given name, family name, docket) from a filled-in USPTO cover sheet (PTO/SB/16)."""
    from pypdf import PdfReader

    f = PdfReader(app.cover).get_fields() or {}

    def v(name):
        return str((f.get(name) or {}).get("/V", "") or "")

    return (v("Given Name first and middle if anyRow1"), v("Family Name or SurnameRow1"), v("DOCKET NUMBER"))


def init(app: Application, cpc: list[str], given: str | None, family: str | None) -> None:
    if app.report.exists():
        raise SystemExit(f"{app.report} exists already")
    if not app.st96.exists():
        raise SystemExit(f"{app.id}: no st96/{app.id}.xml yet: run antecedent build first")
    if not (given and family) and app.cover.exists():
        g, f, _ = cover_names(app)
        given, family = given or g, family or f
    if not (given and family):
        raise SystemExit(
            f"{app.id}: name the first inventor with --given-name and --family-name "
            "(or fill in filing/cover-sheet-PTO-SB-16.pdf)"
        )
    app.report.parent.mkdir(parents=True, exist_ok=True)
    saxon_report(
        app,
        "-it:new",
        f"app-xml={tools.uri(app.st96)}",
        f"docket={app.id}",
        f"given-name={given}",
        f"family-name={family}",
        f"cpc={';'.join(cpc)}",
    )
    print(f"{app.id}: search report started in {app.report}")


def filed(app: Application, number: str, date: str) -> None:
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise SystemExit(f"filing date as YYYY-MM-DD expected, not {date!r}") from None
    if not re.fullmatch(r"6[0-9]/\d{3},\d{3}", number):
        raise SystemExit(f"provisional application number like 63/123,456 expected, not {number!r}")
    if not app.report.exists():
        raise SystemExit(f"no search report yet: run  antecedent search init {app.id} --cpc …  first")
    saxon_report(app, f"-s:{app.report}", f"application-number={number}", f"filing-date={date}")
    print(f"{app.id}: provisional {number}, filed {date}, recorded in {app.report}")


def gate(app: Application, before_filing: bool) -> None:
    if not app.report.exists():
        raise SystemExit(f"no search report yet: run  antecedent search init {app.id} --cpc …  first")
    number = ET.parse(app.report).find(".//com:ApplicationNumberText", NS).text
    if number == NOT_FILED and not before_filing:
        raise Refused(
            "refused: the application is not filed yet (record it with `antecedent search filed`), "
            "or pass --before-filing to accept sending this request to an outside server"
        )


async def google_patents(query: str, cpc: list[str], npl: bool, limit: int) -> dict:
    from patent_client_agents.google_patents import api as gp

    r = await gp.search(
        gp.GooglePatentsSearchInput(
            keywords=[query], cpc_codes=[c.replace(" ", "") for c in cpc] or None, include_npl=npl, page_size=limit
        )
    )
    d = r.model_dump(mode="json")
    return {
        "database": "Google Patents" + (" (with Google Scholar)" if npl else ""),
        "system": f"patent-client-agents {_version('patent-client-agents')}",
        "total": d["total_results"],
        "request": d["query_url"],
        "results": d["results"],
    }


def openalex(query: str, limit: int) -> dict:
    import pyalex

    if os.environ.get("OPENALEX_API_KEY"):
        pyalex.config.api_key = os.environ["OPENALEX_API_KEY"]
    try:
        results = pyalex.Works().search(query).get(per_page=limit)
    except Exception as e:
        if "429" in str(e):
            raise SystemExit(
                "OpenAlex refused: the daily allowance without a key is used up. Get a free key "
                "at openalex.org/settings/api and set OPENALEX_API_KEY"
            ) from e
        raise
    return {
        "database": "OpenAlex",
        "system": f"pyalex {_version('pyalex')}",
        "total": results.meta.get("count", len(results)),
        "request": query,
        "results": list(results),
    }


SOURCES = ("google-patents", "openalex")


def run(
    app: Application,
    source: str,
    query: str,
    cpc: list[str],
    npl: bool = False,
    limit: int = 20,
    before_filing: bool = False,
    replay: Path | None = None,
) -> Path:
    gate(app, before_filing)
    guard_query(query, app)
    if replay is not None:
        got = json.loads(replay.read_text(encoding="utf-8"))
    elif source == "google-patents":
        got = asyncio.run(google_patents(query, cpc, npl, limit))
    else:
        got = openalex(query, limit)
    stamp = datetime.datetime.now().astimezone()
    raw = {
        "source": source,
        "query": query,
        "cpc": cpc,
        "run_at": stamp.isoformat(timespec="seconds"),
        **{k: v for k, v in got.items() if k not in ("source", "query", "cpc", "run_at")},
    }
    app.raw.mkdir(parents=True, exist_ok=True)
    raw_file = app.raw / f"{stamp:%Y%m%dT%H%M%S}-{source}.json"
    n = 1
    while raw_file.exists():
        n += 1
        raw_file = app.raw / f"{stamp:%Y%m%dT%H%M%S}-{n}-{source}.json"
    raw_file.write_text(json.dumps(raw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    saxon_report(app, f"-s:{app.report}", f"raw={tools.uri(raw_file)}", f"cpc={';'.join(cpc)}")
    print(f"{source}: {got['total']} found, {len(got['results'])} read; raw answer kept in {raw_file}")
    return raw_file


KEEP = (
    "patent_number",
    "kind_code",
    "title",
    "abstract",
    "filing_date",
    "priority_date",
    "publication_date",
    "grant_date",
    "original_assignee",
    "inventors",
    "claims",
    "structured_limitations",
    "description",
    "pdf_url",
)


def fetch(
    app: Application, seqs: list[str], all_: bool = False, before_filing: bool = False, replay: Path | None = None
) -> None:
    """Full text of cited patents (by public number only), for comparing them claim by claim.
    With replay, documents are read from <replay>/<number>.json instead of Google Patents."""
    gate(app, before_filing)
    wanted = set(seqs)
    cites = []
    for c in ET.parse(app.report).iterfind(".//pat:ReferenceCitation", NS):
        doc = c.find("com:PatentCitation/com:CitedPatentDocumentIdentification", NS)
        seq = c.get(f"{{{NS['com']}}}sequenceNumber")
        if doc is not None and (all_ or seq in wanted):
            number = "".join(
                doc.findtext(f"com:{t}", "", NS) for t in ("IPOfficeCode", "DocumentNumber", "PatentDocumentKindCode")
            )
            cites.append((seq, number))
    missing = wanted - {s for s, _ in cites}
    if missing:
        raise SystemExit(f"not patent citations in the report: {' '.join(sorted(missing, key=int))}")
    app.prior_art.mkdir(parents=True, exist_ok=True)

    async def get(number):
        if replay is not None:
            return json.loads((replay / f"{number}.json").read_text(encoding="utf-8"))
        from patent_client_agents.google_patents import api as gp

        return (await gp.fetch(number)).model_dump(mode="json")

    async def get_all():
        for seq, number in cites:
            f = app.prior_art / f"{seq}-{number}.json"
            if f.exists():
                print(f"{seq}: {number} already fetched")
                continue
            try:
                d = await get(number)
            except Exception as e:  # one failure should not lose the others
                print(f"{seq}: {number} not fetched: {e}")
                continue
            d["description"] = d.get("description_markdown") or d.get("description")
            f.write_text(json.dumps({k: d.get(k) for k in KEEP}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{seq}: {number} saved to {f}")

    asyncio.run(get_all())


def assess(app: Application, file: Path) -> None:
    tmp = app.report.with_suffix(".new.xml")
    tools.saxon(f"-s:{app.report}", f"-xsl:{tools.XML / 'assess.xsl'}", f"-o:{tmp}", f"assessment={tools.uri(file)}")
    replace_checked(app.report, tmp)
    print(f"assessment recorded in {app.report}")


def ids(ws: Workspace, app: Application, application: str | None = None) -> int:
    """The disclosure statement as USPTO IDS XML (ids.xsl), each part checked against the schema
    of form PTO/SB/08. Returns 1 while a cited document lacks its date or patentee."""
    out = ws.build / "ids"
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob(f"{app.id}-ids-*.xml"):
        old.unlink()
    art = app.prior_art
    r = tools.saxon(
        f"-s:{app.report}",
        f"-xsl:{tools.XML / 'ids.xsl'}",
        f"out-dir={tools.uri(out, directory=True).rstrip('/')}",
        f"prior-art={tools.uri(art, directory=True) if art.exists() else ''}",
        f"application={application or ''}",
        check=False,
    )
    if r.returncode:
        raise SystemExit(r.stderr)
    parts = sorted(out.glob(f"{app.id}-ids-*.xml"))
    ok, messages = tools.validate(tools.IDS_XSD, *parts)
    print(r.stdout, end="")
    if not ok:
        raise SystemExit(f"a part fails the USPTO's IDS schema:\n{messages}")
    print(f"{len(parts)} part(s) in {out}, each valid against the USPTO's IDS schema (form PTO/SB/08)")
    return 1 if "MISSING" in r.stdout else 0
