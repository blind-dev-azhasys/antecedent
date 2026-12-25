# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The workspace as one corpus, and as a BaseX database for XQuery.

    build/corpus/patents.xml         corpus.xsl (xsltproc, XSLT 1.0 + EXSLT): every application:
                                     title, abstract, sections, headings, numbered paragraphs,
                                     tables, and claims with kind and parents
    build/corpus/applications/<id>.xml   the same, one file per application
    build/corpus/patents.json        corpus-json.xq (BaseX): the same as JSON
    build/corpus/digest.xml          digest.xq (BaseX): titles, abstracts, outlines, claims and
                                     prior art of every application, with indexes of numbers
                                     shared between applications, cross-references and definitions

The database, named "antecedent", is remade for each run in build/basex (BaseX's DBPATH):
ST.96 bodies under bodies/, search reports under research/, bibliographic data under
bibliographic/, provenance under provenance/, family records under family/.
"""

from __future__ import annotations

import re
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

from antecedent import tools
from antecedent.workspace import Application, Workspace

PROLOG = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
    "prov": "http://www.w3.org/ns/prov#",
}


def write_list(apps: list[Application], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<applications>"]
    lines += [
        f"  <application id={quoteattr(a.id)} href={quoteattr(tools.uri(a.st96))}/>" for a in apps if a.st96.exists()
    ]
    lines.append("</applications>")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def corpus_xml(apps: list[Application], out: Path, *, split: bool = False, wrap: int = 0) -> Path:
    """build/corpus/patents.xml (and, with split, one file per application)."""
    listing = write_list(apps, out.parent / "list.xml")
    xsltproc = tools.find("xsltproc")
    tools.run([*xsltproc, "--param", "wrap", str(wrap), "-o", out, tools.XML / "corpus.xsl", listing])
    if split:
        each = out.parent / "applications"
        each.mkdir(parents=True, exist_ok=True)
        for old in each.glob("*.xml"):
            old.unlink()
        tools.run(
            [
                *xsltproc,
                "--param",
                "split",
                "1",
                "--param",
                "wrap",
                str(wrap),
                "--stringparam",
                "out",
                tools.uri(each, directory=True),
                "-o",
                out.parent / "split.xml",
                tools.XML / "corpus.xsl",
                listing,
            ]
        )
        (out.parent / "split.xml").unlink(missing_ok=True)
    return out


def make_corpus(ws: Workspace, apps: list[Application], wrap: int = 0, log=print) -> dict[str, Path]:
    out = ws.build / "corpus"
    out.mkdir(parents=True, exist_ok=True)
    patents = corpus_xml(apps, out / "patents.xml", split=True, wrap=wrap)
    json_out, digest = out / "patents.json", out / "digest.xml"
    tools.basex("-b", f"corpus={patents}", "-o", json_out, tools.XML / "corpus-json.xq")
    tools.basex(
        "-b",
        f"corpus={patents}",
        "-b",
        f"workspace={tools.uri(ws.root, directory=True)}",
        "-o",
        digest,
        tools.XML / "digest.xq",
    )
    summary = query(ws, apps, (tools.XML / "check.xq").read_text(encoding="utf-8"))
    for line in summary.splitlines():
        if line.strip():
            log(f"  {line}")
    return {
        "patents.xml": patents,
        "patents.json": json_out,
        "digest.xml": digest,
        "applications": out / "applications",
    }


def documents(apps: list[Application]) -> list[tuple[str, Path]]:
    """(database path, file) for every record of the applications."""
    docs = []
    for a in apps:
        for folder, f in (
            ("bodies", a.st96),
            ("research", a.report),
            ("bibliographic", a.bibliographic),
            ("provenance", a.provenance),
            ("family", a.family),
        ):
            if f.exists():
                docs.append((f"{folder}/{a.id}.xml", f))
    return docs


def with_prolog(q: str) -> str:
    """Declare pat, com and prov unless the query does."""
    decls = "".join(
        f"declare namespace {k} = '{v}';\n"
        for k, v in PROLOG.items()
        if not re.search(rf"declare\s+namespace\s+{k}\s*=", q)
    )
    m = re.match(r"\s*xquery\s+version\s+[^;]+;", q)
    return q[: m.end()] + "\n" + decls + q[m.end() :] if m else decls + q


def query(ws: Workspace, apps: list[Application], xquery: str) -> str:
    """Load the workspace's records into the BaseX database "antecedent" (in build/basex) and
    run an XQuery on it; returns what the query returns."""
    cmds = [
        "<commands>",
        "<set option='stripws'>false</set>",
        "<set option='ftindex'>true</set>",
        "<create-db name='antecedent'/>",
    ]
    cmds += [f"<add path={quoteattr(path)}>{escape(str(f))}</add>" for path, f in documents(apps)]
    cmds += ["<optimize/>", f"<xquery>{escape(with_prolog(xquery))}</xquery>", "</commands>"]
    ws.build.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="antecedent-basex-") as tmp:
        script = Path(tmp) / "load.bxs"
        script.write_text("\n".join(cmds) + "\n", encoding="utf-8")
        return tools.basex(script, dbpath=ws.build / "basex").stdout
