# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The switch to the ST.96 file as master copy (master.py)."""

import shutil
import subprocess

import pytest

from antecedent import master
from antecedent.workspace import Workspace
from conftest import FIX


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=test@users.noreply.github.com", *args],
        capture_output=True,
        text=True,
        check=True,
    )


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "antecedent.xml").write_text(
        '<applications><application id="BIKE-1" dir="bike-1"/></applications>', encoding="utf-8"
    )
    app = tmp_path / "bike-1"
    for d in ("filing", "research", "st96"):
        (app / d).mkdir(parents=True)
    (app / "filing/specification.md").write_text("# A LUBRICANT FOR BICYCLE CHAINS\n", encoding="utf-8")
    shutil.copy(FIX / "BIKE-1.xml", app / "st96/BIKE-1.xml")
    report = (FIX / "search-report.xml").read_text(encoding="utf-8")
    (app / "research/search-report.xml").write_text(
        report.replace("<pat:FilingDate>2026-12-28</pat:FilingDate>", ""), encoding="utf-8"
    )
    return tmp_path, report


def test_master_switch_in_git(repo):
    root, report = repo
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    git(root, "add", "-A")
    git(root, "commit", "-qm", "draft")
    app = Workspace.load(root).app("BIKE-1")
    with pytest.raises(SystemExit, match="not recorded"):
        master.switch(app)
    (app.report).write_text(report, encoding="utf-8")
    with pytest.raises(SystemExit, match="commit or set aside"):
        master.switch(app)
    git(root, "commit", "-qam", "filed")
    assert "BIKE-1-provisional-as-filed" in master.switch(app)
    assert app.spec_as_filed.exists() and not app.spec.exists()
    assert git(root, "tag", "-l").stdout.strip() == "BIKE-1-provisional-as-filed"
    assert (
        "R  bike-1/filing/specification.md -> bike-1/filing/specification-as-filed.md"
        in git(root, "status", "--porcelain").stdout
    )
    with pytest.raises(SystemExit, match="master copy already"):
        master.switch(app)


def test_master_switch_outside_git(repo, monkeypatch):
    root, report = repo
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(root.parent))
    app = Workspace.load(root).app("BIKE-1")
    app.report.write_text(report, encoding="utf-8")
    assert master.switch(app).endswith("master copy.")
    assert app.spec_as_filed.exists() and not app.spec.exists()
