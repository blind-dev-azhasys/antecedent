# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""antecedent init: a new workspace, and a new application in it."""

from __future__ import annotations

from pathlib import Path

from antecedent.workspace import MANIFEST, Workspace, WorkspaceError, add_to_manifest

GITIGNORE = """# Made by antecedent; remade on demand.
build/
.tools/
.schemas/
"""

SPECIFICATION = """# {title}

## CROSS-REFERENCE TO RELATED APPLICATIONS

Not applicable.

## TECHNICAL FIELD

The present disclosure relates to a device having a housing.

## BACKGROUND

Describe the problem and the known approaches here.

## SUMMARY

A device comprises a housing. The housing holds the parts described below.

## BRIEF DESCRIPTION OF THE DRAWINGS

FIG. 1 is a view of the device.

## DETAILED DESCRIPTION

Describe each embodiment here, one numbered paragraph per block of text.

## CLAIMS

1. A device comprising a housing.

2. The device of claim 1, wherein the housing is closed.

## ABSTRACT

A device comprises a housing.
"""


def init(
    root: Path, app_id: str | None = None, folder: str | None = None, title: str = "TITLE OF THE INVENTION", log=print
) -> None:
    root.mkdir(parents=True, exist_ok=True)
    manifest = root / MANIFEST
    if not manifest.exists():
        add_to_manifest_empty(manifest)
        log(f"workspace: {manifest}")
    if not (root / ".gitignore").exists():
        (root / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    if app_id is None:
        return
    folder = folder or app_id.lower()
    target = root / folder
    if target.exists() and any(target.iterdir()):
        raise WorkspaceError(f"{target} exists and is not empty")
    add_to_manifest(manifest, app_id, folder)
    app = Workspace.load(root).app(app_id)
    for d in ("filing", "st96", "research"):
        (app.dir / d).mkdir(parents=True, exist_ok=True)
    app.spec.write_text(SPECIFICATION.format(title=title.upper()), encoding="utf-8")
    log(f"{app_id}: {app.spec.relative_to(root)} (edit it, then run antecedent build)")


def add_to_manifest_empty(manifest: Path) -> None:
    manifest.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<!-- The applications of this workspace. dir is relative to this file. -->\n"
        "<applications>\n</applications>\n",
        encoding="utf-8",
    )
