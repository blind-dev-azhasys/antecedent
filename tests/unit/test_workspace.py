# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""The workspace manifest, antecedent init, and how tools are found. Pure Python."""

import os
import stat

import pytest

from antecedent import scaffold, tools
from antecedent.workspace import Workspace, WorkspaceError, add_to_manifest
from conftest import EXAMPLES


def test_the_example_manifest():
    ws = Workspace.load(EXAMPLES)
    assert [a.id for a in ws.applications] == ["BIKE-1", "BIKE-2"]
    app = ws.app("BIKE-1")
    assert app.st96 == EXAMPLES / "bike-1/st96/BIKE-1.xml"
    assert app.report == EXAMPLES / "bike-1/research/search-report.xml"
    assert ws.select(["BIKE-2"])[0].id == "BIKE-2"
    with pytest.raises(WorkspaceError, match="no application 'NOPE'"):
        ws.app("NOPE")


@pytest.mark.parametrize(
    "manifest, message",
    [
        ('<applications><application id="-bad"/></applications>', "must match"),
        ('<applications><application id="A" dir="../out"/></applications>', "inside the workspace"),
        ('<applications><application id="A"/><application id="A" dir="b"/></applications>', "listed twice"),
        ("<apps/>", "root element"),
        ("<applications>", "not well-formed"),
    ],
)
def test_bad_manifests_are_refused(tmp_path, manifest, message):
    (tmp_path / "antecedent.xml").write_text(manifest, encoding="utf-8")
    with pytest.raises(WorkspaceError, match=message):
        Workspace.load(tmp_path)


def test_no_manifest(tmp_path):
    with pytest.raises(WorkspaceError, match="antecedent init"):
        Workspace.load(tmp_path)


def test_ids_with_dots_and_underscores(tmp_path):
    add_to_manifest(tmp_path / "antecedent.xml", "US_2027.v2-final", "v2")
    assert Workspace.load(tmp_path).app("US_2027.v2-final").dir == tmp_path / "v2"


def test_init_makes_a_workspace_and_an_application(tmp_path):
    scaffold.init(tmp_path, "NEW-1", title="A widget", log=lambda _: None)
    ws = Workspace.load(tmp_path)
    app = ws.app("NEW-1")
    assert app.dir == tmp_path / "new-1"
    assert app.spec.read_text(encoding="utf-8").startswith("# A WIDGET\n")
    assert "build/" in (tmp_path / ".gitignore").read_text(encoding="utf-8")
    with pytest.raises(WorkspaceError, match="listed already"):
        add_to_manifest(ws.manifest, "NEW-1", "other")


def test_tools_from_environment_and_tools_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("SAXON", "java -jar /opt/saxon/saxon-he-12.9.jar")
    tools.configure(tmp_path)
    assert tools.find("saxon") == ["java", "-jar", "/opt/saxon/saxon-he-12.9.jar"]
    monkeypatch.delenv("SAXON")
    monkeypatch.delenv("BASEX", raising=False)
    bindir = tmp_path / ".tools" / "bin"
    bindir.mkdir(parents=True)
    wrapper = bindir / "basex"
    wrapper.write_text("#!/bin/sh\n", encoding="utf-8")
    wrapper.chmod(wrapper.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("ANTECEDENT_TOOLS", str(tmp_path / "nowhere"))
    tools.configure(tmp_path)
    assert tools.find("basex") == [str(wrapper)]
    tools.configure(None)


def test_missing_tool_says_how_to_get_it(tmp_path, monkeypatch):
    monkeypatch.delenv("XELATEX", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    tools.configure(tmp_path)
    with pytest.raises(tools.ToolMissing, match="texlive-xetex"):
        tools.find("xelatex")
    tools.configure(None)


def test_schemas_from_environment(tmp_path, monkeypatch):
    (tmp_path / "st96").mkdir()
    (tmp_path / "st96" / "ApplicationBody_V10_0.xsd").write_text("<x/>", encoding="utf-8")
    monkeypatch.setenv("ANTECEDENT_SCHEMAS", str(tmp_path))
    tools.configure(None)
    assert tools.schemas_dir() == (tmp_path / "st96").resolve()
    monkeypatch.delenv("ANTECEDENT_SCHEMAS")
    tools.configure(None)
    assert os.environ.get("ANTECEDENT_SCHEMAS") is None
