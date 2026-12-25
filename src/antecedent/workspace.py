# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""A workspace: a folder holding antecedent.xml, which lists its applications.

    <applications>
      <application id="BIKE-1" dir="bike-1"/>
    </applications>

Each application folder holds, by convention:

    filing/specification.md          the Markdown source, until the ST.96 file becomes the master
    filing/specification-as-filed.md the source as filed (after `antecedent master`)
    filing/provenance.xml            W3C PROV-XML: who proposed what, from what
    filing/family.xml                ST.96 PatentFamily: later filings (antecedent family)
    filing/*.pdf                     the filing papers (specification, drawings, cover sheet)
    st96/<id>.xml                    ST.96 ApplicationBody (made from the Markdown, or the master)
    st96/<id>-bibliographic.xml      ST.96 BibliographicData (made by antecedent build)
    research/search-report.xml       ST.96 SearchReport (antecedent search)
    research/raw/, research/prior-art/  raw search answers and fetched prior art

Generated output goes to <workspace>/build/.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

MANIFEST = "antecedent.xml"
ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


class WorkspaceError(Exception):
    """A workspace or application that cannot be used as asked."""


@dataclass(frozen=True)
class Application:
    id: str
    dir: Path

    @property
    def spec(self) -> Path:
        return self.dir / "filing" / "specification.md"

    @property
    def spec_as_filed(self) -> Path:
        return self.dir / "filing" / "specification-as-filed.md"

    @property
    def st96(self) -> Path:
        return self.dir / "st96" / f"{self.id}.xml"

    @property
    def bibliographic(self) -> Path:
        return self.dir / "st96" / f"{self.id}-bibliographic.xml"

    @property
    def report(self) -> Path:
        return self.dir / "research" / "search-report.xml"

    @property
    def raw(self) -> Path:
        return self.dir / "research" / "raw"

    @property
    def prior_art(self) -> Path:
        return self.dir / "research" / "prior-art"

    @property
    def provenance(self) -> Path:
        return self.dir / "filing" / "provenance.xml"

    @property
    def family(self) -> Path:
        return self.dir / "filing" / "family.xml"

    @property
    def cover(self) -> Path:
        return self.dir / "filing" / "cover-sheet-PTO-SB-16.pdf"

    @property
    def spec_pdf(self) -> Path:
        return self.dir / "filing" / "specification.pdf"

    @property
    def drawings_pdf(self) -> Path:
        return self.dir / "filing" / "drawings.pdf"


class Workspace:
    def __init__(self, root: Path, applications: list[Application]):
        self.root = root
        self.applications = applications

    @property
    def manifest(self) -> Path:
        return self.root / MANIFEST

    @property
    def build(self) -> Path:
        return self.root / "build"

    @classmethod
    def load(cls, root: Path | str | None = None) -> Workspace:
        root = Path(root or ".").resolve()
        manifest = root / MANIFEST
        if not manifest.exists():
            raise WorkspaceError(f"no {MANIFEST} in {root}: run `antecedent init` there, or pass --workspace DIR")
        return cls(root, parse_manifest(manifest))

    def app(self, app_id: str) -> Application:
        for a in self.applications:
            if a.id == app_id:
                return a
        known = ", ".join(a.id for a in self.applications) or "none"
        raise WorkspaceError(f"no application {app_id!r} in {self.manifest} (known: {known})")

    def select(self, ids: list[str] | None) -> list[Application]:
        """The applications named, in the order given; all of them when none are named."""
        if not ids:
            return list(self.applications)
        return [self.app(i) for i in ids]


def parse_manifest(manifest: Path) -> list[Application]:
    try:
        root = ET.parse(manifest).getroot()
    except ET.ParseError as e:
        raise WorkspaceError(f"{manifest}: not well-formed XML: {e}") from e
    if root.tag != "applications":
        raise WorkspaceError(f"{manifest}: the root element must be <applications>")
    base = manifest.parent.resolve()
    apps: list[Application] = []
    for el in root.findall("application"):
        app_id = el.get("id", "")
        if not ID_RE.fullmatch(app_id):
            raise WorkspaceError(f"{manifest}: application id {app_id!r} must match {ID_RE.pattern}")
        if any(a.id == app_id for a in apps):
            raise WorkspaceError(f"{manifest}: application {app_id} is listed twice")
        rel = el.get("dir") or app_id.lower()
        folder = (base / rel).resolve()
        if Path(rel).is_absolute() or not folder.is_relative_to(base):
            raise WorkspaceError(f"{manifest}: {app_id}: dir {rel!r} must be a folder inside the workspace")
        apps.append(Application(app_id, folder))
    return apps


def add_to_manifest(manifest: Path, app_id: str, folder: str) -> None:
    """Add an application to antecedent.xml (made if missing), keeping the rest as it is."""
    if not ID_RE.fullmatch(app_id):
        raise WorkspaceError(f"application id {app_id!r} must match {ID_RE.pattern}")
    if not manifest.exists():
        manifest.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            "<!-- The applications of this workspace. dir is relative to this file. -->\n"
            "<applications>\n</applications>\n",
            encoding="utf-8",
        )
    apps = parse_manifest(manifest)
    if any(a.id == app_id for a in apps):
        raise WorkspaceError(f"{manifest}: {app_id} is listed already")
    text = manifest.read_text(encoding="utf-8")
    line = f'  <application id="{app_id}" dir="{folder}"/>\n'
    if "</applications>" not in text:
        raise WorkspaceError(f"{manifest}: no closing </applications>")
    head, tail = text.rsplit("</applications>", 1)
    manifest.write_text(head + line + "</applications>" + tail, encoding="utf-8")
