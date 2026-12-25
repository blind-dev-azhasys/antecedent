# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Typeset PDFs of the applications: ST.96 -> corpus XML (corpus.xsl) -> LaTeX (latex.xsl,
xsltproc) -> PDF (XeLaTeX).

Layout after 37 CFR 1.52: letter paper; margins of at least 2.5 cm left and 2 cm top, right
and bottom; 1.5 line spacing; page numbers at the foot; numbered paragraphs; claims from a new
page; the abstract on a page of its own. TeX ligatures, the "ff" and "fi" ligatures and
hyphenation are off, so the PDF's text layer reads back as written.

Fonts: --mainfont / ANTECEDENT_MAINFONT (default TeX Gyre Termes, which TeX Live ships) and
--monofont / ANTECEDENT_MONOFONT (default DejaVu Sans Mono, falling back to Menlo and then
Latin Modern Mono).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from antecedent import tools
from antecedent.corpus import corpus_xml
from antecedent.workspace import Application, Workspace

DEFAULT_MAINFONT = "TeX Gyre Termes"
DEFAULT_MONOFONT = "DejaVu Sans Mono"


def typeset(
    ws: Workspace,
    apps: list[Application],
    *,
    mainfont: str | None = None,
    monofont: str | None = None,
    to_filing: bool = False,
    log=print,
) -> list[Path]:
    mainfont = mainfont or os.environ.get("ANTECEDENT_MAINFONT") or DEFAULT_MAINFONT
    monofont = monofont or os.environ.get("ANTECEDENT_MONOFONT") or DEFAULT_MONOFONT
    xelatex = tools.find("xelatex")
    out = ws.build / "latex"
    out.mkdir(parents=True, exist_ok=True)
    patents = corpus_xml(apps, out / "patents.xml")
    tools.run(
        [
            *tools.find("xsltproc"),
            "--stringparam",
            "out",
            tools.uri(out, directory=True),
            "--stringparam",
            "mainfont",
            mainfont,
            "--stringparam",
            "monofont",
            monofont,
            "-o",
            out / "latex.txt",
            tools.XML / "latex.xsl",
            patents,
        ]
    )
    made = []
    for app in apps:
        tex = out / f"{app.id}.tex"
        if not tex.exists():
            log(f"{app.id}: no ST.96 file, nothing to typeset")
            continue
        log_file = out / f"{app.id}.log"
        for _ in range(3):  # longtable needs a second run, sometimes a third
            r = tools.run([*xelatex, "-interaction=nonstopmode", "-halt-on-error", tex.name], cwd=out, check=False)
            if r.returncode != 0:
                raise tools.ToolFailed([*xelatex, tex.name], r)
            text = log_file.read_text(encoding="utf-8", errors="replace")
            if "Rerun to get" not in text and "Table widths have changed" not in text:
                break
        pdf = out / f"{app.id}.pdf"
        missing = text.count("Missing character")
        overfull = sum(1 for ln in text.splitlines() if ln.startswith("Overfull"))
        log(f"{app.id}: {pdf.relative_to(ws.root)}; missing characters {missing}, overfull lines {overfull}")
        if to_filing:
            app.spec_pdf.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(pdf, app.spec_pdf)
            log(f"{app.id}: copied to {app.spec_pdf.relative_to(ws.root)}")
        made.append(pdf)
    return made
