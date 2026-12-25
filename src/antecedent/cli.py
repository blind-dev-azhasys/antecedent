# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The antecedent command."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from antecedent import __version__, tools
from antecedent.workspace import Workspace, WorkspaceError

EPILOG = """Every command works on the workspace given by --workspace (default: the current
folder), which holds antecedent.xml. Commands that take application ids act on all
applications of the workspace when none are given.

Confidentiality: `antecedent search` is the only command that talks to outside servers. It
refuses until the provisional's number is recorded, and it never sends text copied from the
application. Everything else runs on this machine."""


def _workspace(args) -> Workspace:
    root = getattr(args, "workspace", None) or args.workspace_main or "."
    ws = Workspace.load(root)
    tools.configure(ws.root)
    return ws


def cmd_init(args) -> int:
    from antecedent import scaffold

    root = Path(getattr(args, "workspace", None) or args.workspace_main or ".").resolve()
    scaffold.init(root, args.id, args.dir, args.title)
    return 0


def cmd_build(args) -> int:
    from antecedent import build

    ws = _workspace(args)
    build.build(ws.select(args.ids))
    return 0


def _check(ws, apps) -> int:
    from antecedent import records

    res = records.check(ws, apps)
    records.report(res)
    print(f"JUnit result: {(ws.build / 'records.xml').relative_to(ws.root)}")
    return 0 if res.ok else 1


def cmd_check(args) -> int:
    from antecedent import build

    ws = _workspace(args)
    apps = ws.select(args.ids)
    if not args.no_build:
        build.build(apps)
    return _check(ws, apps)


def cmd_claims(args) -> int:
    from antecedent import claims

    ws = _workspace(args)
    found = 0
    for app in ws.select(args.ids):
        lines = claims.findings(app)
        found += len(lines)
        if lines:
            for line in lines:
                print(f"{app.id}: {line}")
        else:
            print(f"{app.id}: no findings")
    if found:
        print(
            f"{found} finding(s) for a person to judge: antecedent basis (MPEP 2173.05(e)) and "
            "support in the description (37 CFR 1.75(d)(1))"
        )
    return 1 if found and not args.exit_zero else 0


def cmd_pdf(args) -> int:
    from antecedent import pdf

    ws = _workspace(args)
    pdf.typeset(ws, ws.select(args.ids), mainfont=args.mainfont, monofont=args.monofont, to_filing=args.filing)
    return 0


def cmd_docx(args) -> int:
    from antecedent import uspto_docx

    ws = _workspace(args)
    failed = False
    for app in ws.select(args.ids):
        if not app.st96.exists():
            print(f"{app.id}: no st96/{app.id}.xml: run antecedent build first")
            failed = True
            continue
        out, body, notes = uspto_docx.build(ws, app)
        problems = uspto_docx.check(out, body)
        failed |= bool(problems)
        print(f"{app.id}: {out.relative_to(ws.root)} {'FAILS' if problems else 'checked'}")
        for line in problems:
            print(f"  MUST FIX  {line}")
        for line in notes:
            print(f"  note      {line}")
    return 1 if failed else 0


def cmd_corpus(args) -> int:
    from antecedent import build, corpus

    ws = _workspace(args)
    apps = ws.select(args.ids)
    if not args.no_check:
        build.build(apps)
        status = _check(ws, apps)
        if status:
            print("corpus not made: fix the failing records first (or pass --no-check)")
            return status
    made = corpus.make_corpus(ws, apps, wrap=args.wrap)
    for name, path in made.items():
        print(f"{name}: {path.relative_to(ws.root)}")
    return 0


def cmd_query(args) -> int:
    from antecedent import corpus

    ws = _workspace(args)
    q = Path(args.file).read_text(encoding="utf-8") if args.file else args.xquery
    if not q:
        print("give an XQuery expression, or --file", file=sys.stderr)
        return 2
    sys.stdout.write(corpus.query(ws, ws.applications, q))
    sys.stdout.write("\n")
    return 0


def cmd_search(args) -> int:
    from antecedent import search

    ws = _workspace(args)
    app = ws.app(args.app)
    if args.search_cmd == "init":
        search.init(app, args.cpc, args.given_name, args.family_name)
    elif args.search_cmd == "filed":
        search.filed(app, args.number, args.date)
    elif args.search_cmd == "run":
        search.run(
            app,
            args.source,
            args.query,
            args.cpc,
            npl=args.npl,
            limit=args.limit,
            before_filing=args.before_filing,
            replay=args.replay,
        )
    elif args.search_cmd == "fetch":
        search.fetch(app, args.seq, all_=args.all, before_filing=args.before_filing, replay=args.replay)
    elif args.search_cmd == "assess":
        search.assess(app, args.file)
    elif args.search_cmd == "ids":
        return search.ids(ws, app, args.application)
    return 0


def cmd_family(args) -> int:
    from antecedent import family

    ws = _workspace(args)
    if args.family_cmd == "add":
        family.add(ws.app(args.app), args.office, args.number, args.date, args.reference)
    else:
        family.show(ws)
    return 0


def cmd_deadlines(args) -> int:
    from antecedent import build, deadlines

    ws = _workspace(args)
    for app in ws.applications:
        build.build_bibliographic(app)
    deadlines.calendar(ws)
    return 0


def cmd_prefiling(args) -> int:
    from antecedent import build, prefiling

    ws = _workspace(args)
    apps = ws.select(args.ids)
    if not args.no_build:
        build.build(apps, log=lambda _line: None)
    text = prefiling.run(ws, apps, python=sys.executable)
    print(text, end="")
    return 1 if "NOT READY" in text else 0


def cmd_prefiling_facts(args) -> int:
    from antecedent import prefiling

    ws = _workspace(args)
    sys.stdout.write(prefiling.facts(ws.app(args.app)))
    return 0


def cmd_master(args) -> int:
    from antecedent import master

    ws = _workspace(args)
    print(master.switch(ws.app(args.app)))
    return 0


def cmd_doctor(args) -> int:
    root = Path(getattr(args, "workspace", None) or args.workspace_main or ".").resolve()
    tools.configure(root)
    status = 0
    for name in tools.TOOLS:
        try:
            print(f"{name:12} {' '.join(tools.find(name))}")
        except tools.ToolMissing as e:
            print(f"{name:12} MISSING: {e}")
            status = 1 if name != "xelatex" else status
    try:
        print(f"{'schemas':12} {tools.schemas_dir()}")
    except tools.ToolMissing as e:
        print(f"{'schemas':12} MISSING: {e}")
        status = 1
    print(f"{'workspace':12} {root / 'antecedent.xml'}" + ("" if (root / "antecedent.xml").exists() else " (none)"))
    return status


def parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-w",
        "--workspace",
        default=argparse.SUPPRESS,
        metavar="DIR",
        help="the workspace folder, holding antecedent.xml (default: the current folder)",
    )

    ap = argparse.ArgumentParser(
        prog="antecedent",
        description="Draft, check, file and research patent applications as standard XML (WIPO ST.96).",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--version", action="version", version=f"antecedent {__version__}")
    ap.add_argument(
        "-w",
        "--workspace",
        dest="workspace_main",
        default=None,
        metavar="DIR",
        help="the workspace folder, holding antecedent.xml (default: the current folder)",
    )
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="COMMAND")

    def add(name, func, help_, **kw):
        s = sub.add_parser(name, help=help_, description=help_, parents=[common], **kw)
        s.set_defaults(func=func)
        return s

    s = add("init", cmd_init, "make a workspace (antecedent.xml), and optionally an application in it")
    s.add_argument("id", nargs="?", help="a new application's id, such as BIKE-1")
    s.add_argument("--dir", help="its folder (default: the id in lower case)")
    s.add_argument("--title", default="TITLE OF THE INVENTION")

    s = add("build", cmd_build, "Markdown specification -> ST.96 XML, and the ST.96 bibliographic data")
    s.add_argument("ids", nargs="*")

    s = add("check", cmd_check, "check every record: WIPO's schemas, the Schematron rules, claim wording")
    s.add_argument("ids", nargs="*")
    s.add_argument("--no-build", action="store_true", help="check the XML as it is, without remaking it")

    s = add(
        "claims",
        cmd_claims,
        "claim wording: antecedent basis and support in the description (exits 1 when there are findings)",
    )
    s.add_argument("ids", nargs="*")
    s.add_argument("--exit-zero", action="store_true", help="exit 0 even when there are findings")

    s = add("pdf", cmd_pdf, "typeset PDFs with XeLaTeX (37 CFR 1.52 layout) into build/latex")
    s.add_argument("ids", nargs="*")
    s.add_argument("--mainfont", help="main font (default: $ANTECEDENT_MAINFONT or TeX Gyre Termes)")
    s.add_argument("--monofont", help="monospace font (default: $ANTECEDENT_MONOFONT or DejaVu Sans Mono)")
    s.add_argument("--filing", action="store_true", help="also copy each PDF to filing/specification.pdf")

    s = add("docx", cmd_docx, "the application as a USPTO DOCX, on the USPTO's template, into build/docx")
    s.add_argument("ids", nargs="*")

    s = add("corpus", cmd_corpus, "the workspace as one corpus: XML, JSON and a digest, into build/corpus")
    s.add_argument("ids", nargs="*")
    s.add_argument("--no-check", action="store_true", help="skip building and checking the records first")
    s.add_argument("--wrap", type=int, default=0, help="break prose into lines of about N characters")

    s = add(
        "query", cmd_query, "load the records into BaseX and run an XQuery (prefixes pat, com and prov are declared)"
    )
    s.add_argument("xquery", nargs="?")
    s.add_argument("--file", help="read the XQuery from a file")

    s = add("search", cmd_search, "prior-art searches, recorded as ST.96 search reports")
    ss = s.add_subparsers(dest="search_cmd", required=True, metavar="STEP")
    t = ss.add_parser("init", help="start the search report", parents=[common])
    t.add_argument("app")
    t.add_argument("--cpc", action="append", required=True, help='a CPC symbol, such as "B62J 31/00"; repeat')
    t.add_argument("--given-name", help="first inventor (default: from the cover sheet)")
    t.add_argument("--family-name")
    t = ss.add_parser("filed", help="record the provisional's number and filing date", parents=[common])
    t.add_argument("app")
    t.add_argument("number", help="like 63/123,456")
    t.add_argument("--date", required=True, help="filing date, YYYY-MM-DD, from the filing receipt")
    t = ss.add_parser("run", help="run a search and record what it finds", parents=[common])
    t.add_argument("app")
    t.add_argument("source", choices=["google-patents", "openalex"])
    t.add_argument("query", help="a few keywords; never text from the application")
    t.add_argument("--cpc", action="append", default=[])
    t.add_argument("--npl", action="store_true", help="Google Patents: include Google Scholar results")
    t.add_argument("--limit", type=int, default=20)
    t.add_argument(
        "--before-filing",
        action="store_true",
        help="accept sending the query to an outside server before the application is filed",
    )
    t.add_argument("--replay", type=Path, help="record this saved answer (JSON) instead of asking the server")
    t = ss.add_parser("fetch", help="full text of cited patents, for claim charts", parents=[common])
    t.add_argument("app")
    t.add_argument("seq", nargs="*", help="citation numbers")
    t.add_argument("--all", action="store_true")
    t.add_argument("--before-filing", action="store_true")
    t.add_argument("--replay", type=Path, help="read <number>.json from this folder instead of Google Patents")
    t = ss.add_parser("assess", help="record an assessment (ST.96: categories, passages, claims)", parents=[common])
    t.add_argument("app")
    t.add_argument("file", type=Path)
    t = ss.add_parser("ids", help="the information disclosure statement as USPTO IDS XML", parents=[common])
    t.add_argument("app")
    t.add_argument("--application", help="the US application it is for (default: the first recorded)")

    s = add("family", cmd_family, "later filings claiming a provisional's date (ST.96 PatentFamily)")
    fs = s.add_subparsers(dest="family_cmd", required=True, metavar="STEP")
    t = fs.add_parser("add", help="record a later filing", parents=[common])
    t.add_argument("app")
    t.add_argument("office", help="WIPO ST.3 code: US, WO (PCT), EP, JP …")
    t.add_argument("number")
    t.add_argument("--date", required=True)
    t.add_argument("--reference", help="its docket (default: <id>-<office>)")
    fs.add_parser("list", help="list the later filings", parents=[common])

    add("deadlines", cmd_deadlines, "filing deadlines as an iCalendar file, build/deadlines.ics")

    s = add("prefiling", cmd_prefiling, "ready to file? records, filing papers, fees, margins (XProc)")
    s.add_argument("ids", nargs="*")
    s.add_argument("--no-build", action="store_true")

    s = sub.add_parser("prefiling-facts", parents=[common])  # used by prefiling.xpl; not listed
    s.add_argument("app")
    s.set_defaults(func=cmd_prefiling_facts)

    s = add("master", cmd_master, "after filing: make st96/<id>.xml the master copy")
    s.add_argument("app")

    add("doctor", cmd_doctor, "show which tools and schemas antecedent finds")
    return ap


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.func(args) or 0
    except (WorkspaceError, tools.ToolMissing) as e:
        print(f"antecedent: {e}", file=sys.stderr)
        return 2
    except tools.ToolFailed as e:
        print(f"antecedent: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"antecedent: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
