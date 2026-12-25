# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Check every machine-readable record of a workspace (records.xpl, XProc 3.1, XML Calabash):
ST.96 bodies (WIPO's schema and application-body.sch, which also warns about claim wording),
ST.96 bibliographic data (schema and bibliographic.sch), ST.96 search reports (schema and
search-report.sch) and W3C PROV-XML provenance (W3C's schema). The JUnit result is kept in
build/records.xml.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

from antecedent import tools
from antecedent.workspace import Application, Workspace

NOT_FILED = "The application is not filed yet"


@dataclass
class Result:
    tests: int = 0
    failures: list[tuple[str, str, str]] = field(default_factory=list)  # (app, record, message)
    warnings: list[tuple[str, str, str]] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)
    passed: list[tuple[str, str]] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.failures


def check(ws: Workspace, apps: list[Application]) -> Result:
    ws.build.mkdir(parents=True, exist_ok=True)
    r = tools.calabash(
        "records.xpl",
        workspace=tools.uri(ws.root, directory=True),
        schemas=tools.uri(tools.schemas_dir(), directory=True),
        prov=tools.uri(tools.PROV_XSD),
        ids=" ".join(a.id for a in apps),
        xmllint=tools.find("xmllint")[0],
    )
    out = ws.build / "records.xml"
    out.write_text(r.stdout, encoding="utf-8")
    return parse(r.stdout)


def parse(junit: str) -> Result:
    res = Result()
    root = ET.fromstring(junit)
    for case in root.iter("testcase"):
        res.tests += 1
        app, name = case.get("classname", ""), case.get("name", "")
        failure = case.find("failure")
        if failure is not None:
            res.failures.append((app, name, f"{failure.get('message')}: {' '.join((failure.text or '').split())}"))
        elif case.find("skipped") is not None:
            res.skipped.append((app, name))
        else:
            res.passed.append((app, name))
        out = case.find("system-out")
        if out is not None:
            for line in (out.text or "").splitlines():
                if line.strip() and not line.strip().startswith(NOT_FILED):
                    res.warnings.append((app, name, line.strip()))
    return res


def report(res: Result, log=print) -> None:
    log(
        f"records: {res.tests} checks, {len(res.passed)} pass, {len(res.failures)} fail, "
        f"{len(res.skipped)} not there yet; {len(res.warnings)} warning(s)"
    )
    for app, name, msg in res.failures:
        log(f"  FAIL     {app} {name}: {msg}")
    for app, name, msg in res.warnings:
        log(f"  warning  {app} {name}: {msg}")
