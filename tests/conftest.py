# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Shared helpers. Every fixture is made up (tests/fixtures, examples/); nothing here sends
anything anywhere: the search sources are replaced by recorded answers.

Tests marked `tools` or `e2e` need Java 25 with Saxon-HE, XML Calabash and BaseX
(scripts/install-tools.sh), xmllint, xsltproc and WIPO's ST.96 schemas
(scripts/fetch-schemas.sh); without them they are skipped, with the reason.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from antecedent import tools
from antecedent.workspace import Workspace

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
EXAMPLES = ROOT / "examples"
NS = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
}


def missing_tools() -> str | None:
    tools.configure(None)
    missing = [n for n in ("saxon", "xmlcalabash", "basex", "xmllint", "xsltproc") if not tools.available(n)]
    try:
        tools.schemas_dir()
    except tools.ToolMissing:
        missing.append("ST.96 schemas")
    if missing:
        return (
            "needs "
            + ", ".join(missing)
            + " (run scripts/install-tools.sh and scripts/fetch-schemas.sh; Java 25 on PATH)"
        )
    return None


def pytest_collection_modifyitems(config, items):
    reason = missing_tools()
    if not reason:
        return
    skip = pytest.mark.skip(reason=reason)
    for item in items:
        if "tools" in item.keywords or "e2e" in item.keywords:
            item.add_marker(skip)


def cli(*args, workspace: Path | None = None, check: bool = False) -> subprocess.CompletedProcess:
    """The real antecedent command, in a child process."""
    cmd = [sys.executable, "-m", "antecedent"]
    if workspace is not None:
        cmd += ["--workspace", str(workspace)]
    r = subprocess.run(cmd + [str(a) for a in args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise AssertionError(f"antecedent {' '.join(map(str, args))} exited {r.returncode}:\n{r.stdout}\n{r.stderr}")
    return r


@pytest.fixture
def base(tmp_path) -> Path:
    """A workspace with one made-up application, BIKE-1: a minimal ST.96 body and a search report
    whose provisional was filed as 63/000,001 on 28 December 2026, with one fetched document."""
    (tmp_path / "antecedent.xml").write_text(
        '<applications><application id="BIKE-1" dir="bike-1"/></applications>\n', encoding="utf-8"
    )
    app = tmp_path / "bike-1"
    for d in ("research/prior-art", "st96", "filing"):
        (app / d).mkdir(parents=True)
    shutil.copy(FIX / "search-report.xml", app / "research/search-report.xml")
    shutil.copy(FIX / "BIKE-1.xml", app / "st96/BIKE-1.xml")
    shutil.copy(FIX / "prior-art/1-US4567890A.json", app / "research/prior-art/1-US4567890A.json")
    tools.configure(tmp_path)
    return tmp_path


def application(base: Path, app_id: str = "BIKE-1"):
    return Workspace.load(base).app(app_id)


def bibliographic(base: Path) -> Path:
    """Remake the made-up application's bibliographic data, as antecedent build does."""
    from antecedent.build import build_bibliographic

    app = application(base)
    build_bibliographic(app)
    return app.bibliographic
