# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Finding and running the external tools: Saxon-HE, XML Calabash, BaseX, xmllint, xsltproc,
XeLaTeX; and the XML files (stylesheets, rules, pipelines, schemas) Antecedent ships.

Each tool is looked up, in order:
  1. its environment variable (SAXON, XMLCALABASH, BASEX, XMLLINT, XSLTPROC, XELATEX), which
     may hold a command with arguments, such as "java -jar /opt/saxon/saxon-he-12.9.jar";
  2. bin/ of $ANTECEDENT_TOOLS, of the workspace's .tools, and of the source checkout's .tools
     (scripts/install-tools.sh puts wrappers there);
  3. PATH, under its usual names.
WIPO's ST.96 schemas are looked up in $ANTECEDENT_SCHEMAS, the workspace's .schemas, the source
checkout's .schemas and ~/.cache/antecedent/schemas (scripts/fetch-schemas.sh puts them there).
"""

from __future__ import annotations

import functools
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
XML = PACKAGE / "xml"
VENDOR = XML / "vendor"
PROV_XSD = XML / "schemas" / "prov" / "prov.xsd"
IDS_XSD = VENDOR / "uspto" / "us-ids-v20.xsd"
_CHECKOUT = PACKAGE.parent.parent
CHECKOUT = _CHECKOUT if (_CHECKOUT / "pyproject.toml").exists() else None

NS = {
    "pat": "http://www.wipo.int/standards/XMLSchema/ST96/Patent",
    "com": "http://www.wipo.int/standards/XMLSchema/ST96/Common",
    "svrl": "http://purl.oclc.org/dsdl/svrl",
}

TOOLS = {  # name -> (environment variable, names on PATH, how to get it)
    "saxon": ("SAXON", ("saxon", "saxon-he"), "run scripts/install-tools.sh (Saxon-HE 12.9)"),
    "xmlcalabash": ("XMLCALABASH", ("xmlcalabash",), "run scripts/install-tools.sh (XML Calabash 3.1.4)"),
    "basex": ("BASEX", ("basex",), "run scripts/install-tools.sh (BaseX 12.3)"),
    "xmllint": ("XMLLINT", ("xmllint",), "install libxml2 (Debian/Ubuntu: apt-get install libxml2-utils)"),
    "xsltproc": ("XSLTPROC", ("xsltproc",), "install libxslt (Debian/Ubuntu: apt-get install xsltproc)"),
    "xelatex": (
        "XELATEX",
        ("xelatex",),
        "install TeX Live with XeLaTeX (Debian/Ubuntu: apt-get install "
        "texlive-xetex texlive-latex-extra texlive-fonts-recommended)",
    ),
}

_workspace_root: Path | None = None


class ToolMissing(Exception):
    """An external tool or the schemas are not installed."""


class ToolFailed(Exception):
    """An external tool ran and failed."""

    def __init__(self, cmd: list[str], result: subprocess.CompletedProcess):
        self.cmd, self.result = cmd, result
        out = (result.stderr or "") + (result.stdout or "")
        super().__init__(f"{Path(cmd[0]).name} failed (exit {result.returncode}):\n{out.strip()}")


def configure(workspace_root: Path | None) -> None:
    """Remember the workspace, whose .tools and .schemas are searched too."""
    global _workspace_root
    _workspace_root = workspace_root
    find.cache_clear()
    schemas_dir.cache_clear()


def _tool_dirs() -> list[Path]:
    dirs = []
    if os.environ.get("ANTECEDENT_TOOLS"):
        dirs.append(Path(os.environ["ANTECEDENT_TOOLS"]) / "bin")
    if _workspace_root is not None:
        dirs.append(_workspace_root / ".tools" / "bin")
    if CHECKOUT is not None:
        dirs.append(CHECKOUT / ".tools" / "bin")
    return dirs


@functools.cache
def find(name: str) -> list[str]:
    """The command (as a list) that runs a tool; ToolMissing if there is none."""
    env, names, how = TOOLS[name]
    if os.environ.get(env):
        return shlex.split(os.environ[env])
    for d in _tool_dirs():
        for n in names:
            if (d / n).is_file() and os.access(d / n, os.X_OK):
                return [str(d / n)]
    for n in names:
        found = shutil.which(n)
        if found:
            return [found]
    raise ToolMissing(f"{name} not found: {how}, or set {env}")


def available(name: str) -> bool:
    try:
        find(name)
        return True
    except ToolMissing:
        return False


@functools.cache
def schemas_dir() -> Path:
    """The folder of WIPO's flattened ST.96 V10_0 schemas."""
    candidates = []
    if os.environ.get("ANTECEDENT_SCHEMAS"):
        candidates.append(Path(os.environ["ANTECEDENT_SCHEMAS"]))
    if _workspace_root is not None:
        candidates.append(_workspace_root / ".schemas")
    if CHECKOUT is not None:
        candidates.append(CHECKOUT / ".schemas")
    candidates.append(Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "antecedent" / "schemas")
    for c in candidates:
        for d in (c / "st96", c):
            if (d / "ApplicationBody_V10_0.xsd").exists():
                return d.resolve()
    raise ToolMissing(
        "WIPO's ST.96 V10_0 schemas not found: run scripts/fetch-schemas.sh, "
        "or set ANTECEDENT_SCHEMAS to the folder holding them"
    )


def st96_xsd(kind: str) -> Path:
    """kind: ApplicationBody, BibliographicData, SearchReport."""
    return schemas_dir() / f"{kind}_V10_0.xsd"


def run(
    cmd: list,
    *,
    check: bool = True,
    cwd: Path | None = None,
    stdin: str | None = None,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    cmd = [str(c) for c in cmd]
    r = subprocess.run(
        cmd, capture_output=True, text=True, cwd=cwd, input=stdin, env={**os.environ, **env} if env else None
    )
    if check and r.returncode != 0:
        raise ToolFailed(cmd, r)
    return r


def saxon(*args, check: bool = True) -> subprocess.CompletedProcess:
    """Saxon-HE's XSLT processor: -s:source -xsl:stylesheet -o:output name=value …"""
    return run([*find("saxon"), *args], check=check)


def xslt(source: Path, stylesheet: str, output: Path | None = None, **params: str) -> str:
    """Run one of Antecedent's stylesheets with Saxon; returns its standard output."""
    args = [f"-s:{source}", f"-xsl:{XML / stylesheet}"]
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        args.append(f"-o:{output}")
    args += [f"{k.replace('_', '-')}={v}" for k, v in params.items()]
    return saxon(*args).stdout


def calabash(pipeline: str, **options: str) -> subprocess.CompletedProcess:
    """Run one of Antecedent's XProc pipelines with XML Calabash."""
    args = [str(XML / pipeline)] + [f"{k}={v}" for k, v in options.items()]
    return run([*find("xmlcalabash"), *args])


def basex(*args, check: bool = True, dbpath: Path | None = None) -> subprocess.CompletedProcess:
    """BaseX standalone. dbpath: where its databases live (passed as the system property
    org.basex.DBPATH through BASEX_JVM, which BaseX's own launch scripts read)."""
    env = None
    if dbpath is not None:
        jvm = os.environ.get("BASEX_JVM", "")
        env = {"BASEX_JVM": f"{jvm} -Dorg.basex.DBPATH={dbpath}".strip()}
    return run([*find("basex"), *args], check=check, env=env)


def validate(xsd: Path, *files: Path) -> tuple[bool, str]:
    """XML Schema validation with xmllint: (valid, messages)."""
    r = run([*find("xmllint"), "--noout", "--schema", xsd, *files], check=False)
    return r.returncode == 0, r.stderr


def uri(path: Path, directory: bool = False) -> str:
    """A file URI; for a folder it ends in /."""
    u = Path(path).resolve().as_uri()
    return u + "/" if directory and not u.endswith("/") else u


@functools.cache
def _compiled_schematron(sch: Path, mtime: float) -> Path:
    out = Path(tempfile.mkdtemp(prefix="antecedent-sch-")) / (sch.stem + ".xsl")
    saxon(f"-xsl:{VENDOR / 'schxslt2' / 'transpile.xsl'}", f"-s:{sch}", f"-o:{out}")
    # The compiled stylesheet lives elsewhere: point its xsl:include and xsl:import at the
    # stylesheets next to the schema.
    text = re.sub(
        r'(<xsl:(?:include|import)\b[^>]*?\shref=")([^"]+)(")',
        lambda m: m.group(1) + urllib.parse.urljoin(sch.parent.as_uri() + "/", m.group(2)) + m.group(3),
        out.read_text(encoding="utf-8"),
    )
    out.write_text(text, encoding="utf-8")
    return out


def schematron(doc: Path, sch: Path | str) -> dict[str, list[str]]:
    """Findings of an ISO Schematron schema on a document, by role:
    {'error': [...], 'warning': [...], 'todo': [...]}. Compiled by SchXslt2, run by Saxon-HE."""
    sch = Path(sch) if Path(sch).is_absolute() else XML / sch
    rules = _compiled_schematron(sch, sch.stat().st_mtime)
    r = saxon(f"-xsl:{rules}", f"-s:{doc}")
    return svrl_findings(r.stdout)


def svrl_findings(svrl: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {"error": [], "warning": [], "todo": []}
    svrl_ns = "{" + NS["svrl"] + "}"
    for f in ET.fromstring(svrl).iter():
        if f.tag in (svrl_ns + "failed-assert", svrl_ns + "successful-report"):
            role = f.get("role") or "error"
            text = f.find(svrl_ns + "text")
            out.setdefault(role, []).append(
                " ".join("".join(text.itertext() if text is not None else f.itertext()).split())
            )
    return out
