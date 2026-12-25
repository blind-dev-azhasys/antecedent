# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Make an application's ST.96 file its master copy, once the provisional is filed.

Until then filing/specification.md is the source and `antecedent build` remakes st96/<id>.xml
from it. After filing, the provisional's text is fixed and the non-provisional is drafted from
the XML: edit st96/<id>.xml; `antecedent check` checks it, `antecedent pdf` typesets it and
`antecedent docx` writes the USPTO DOCX. This:
  1. refuses unless the provisional's filing date is recorded (antecedent search filed);
  2. if the application is in a git repository: refuses while it has uncommitted changes, and
     tags the repository <id>-provisional-as-filed;
  3. renames filing/specification.md to filing/specification-as-filed.md (with git mv in a
     repository), so `antecedent build` leaves the XML alone.
It does not commit; review the change and commit it yourself.
"""

from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET

from antecedent.workspace import Application

NS = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
}


def git(app: Application, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(app.dir), *args], capture_output=True, text=True)


def switch(app: Application) -> str:
    ident = ET.parse(app.report).getroot().find("pat:ApplicationIdentification", NS) if app.report.exists() else None
    date = ident.findtext("pat:FilingDate", "", NS) if ident is not None else ""
    number = ident.findtext("com:ApplicationNumber/com:ApplicationNumberText", "", NS) if ident is not None else ""
    if not date:
        raise SystemExit(
            f"{app.id}: the provisional's filing date is not recorded (antecedent search filed); not switching"
        )
    if not app.spec.exists():
        raise SystemExit(f"{app.id}: st96/{app.id}.xml is the master copy already")
    if not app.st96.exists():
        raise SystemExit(f"{app.id}: no st96/{app.id}.xml: run antecedent build first")
    in_git = git(app, "rev-parse", "--is-inside-work-tree").stdout.strip() == "true"
    tag = f"{app.id}-provisional-as-filed"
    if in_git:
        if git(app, "status", "--porcelain", "--", ".").stdout.strip():
            raise SystemExit(f"{app.id}: commit or set aside the changes in {app.dir} first")
        if git(app, "rev-parse", "-q", "--verify", f"refs/tags/{tag}").returncode != 0:
            r = git(app, "tag", "-a", tag, "-m", f"{app.id} provisional {number} as filed on {date}")
            if r.returncode:  # no git identity configured: a lightweight tag needs none
                r = git(app, "tag", tag)
            if r.returncode:
                raise SystemExit(f"{app.id}: could not tag: {r.stderr.strip()}")
        r = git(app, "mv", "filing/specification.md", "filing/specification-as-filed.md")
        if r.returncode:
            raise SystemExit(f"{app.id}: git mv failed: {r.stderr.strip()}")
    else:
        app.spec.rename(app.spec_as_filed)
    return f"{app.id}: st96/{app.id}.xml is now the master copy" + (
        f"; tagged {tag}. Review with  git diff --cached  and commit." if in_git else "."
    )
