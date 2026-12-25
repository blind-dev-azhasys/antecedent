# Antecedent

Antecedent is a toolkit for drafting, checking, filing and researching patent applications, kept
as standard XML. You write the specification in Markdown. Antecedent turns it into a WIPO ST.96
application body and checks it with schemas and rules. It typesets the PDF and the USPTO DOCX,
keeps a search report of prior art, writes the information disclosure statement and tracks later
filings and their deadlines. Before you file, it tells you whether the application is ready.

The name comes from *antecedent basis*: in a claim, "the wax" needs an earlier "a wax". Antecedent
checks this for you.

> **Status:** early (0.1.0). Antecedent is a tool for people who draft their own applications.
> It is not legal advice. Check every paper against the rules of the office before you file.

## Why standard XML

Each record is a document in an open standard. Any XML tool can read it, and none of it needs
Antecedent to stay useful:

| Record | Standard |
|---|---|
| Specification, claims, abstract | [WIPO ST.96](https://www.wipo.int/standards/en/st96/) `ApplicationBody` |
| Bibliographic data, later filings | WIPO ST.96 `BibliographicData`, `PatentFamily` |
| Prior-art search and assessments | WIPO ST.96 `SearchReport` (citations, categories X/Y/A, passages, claims) |
| Where each figure and number came from | [W3C PROV-XML](https://www.w3.org/TR/prov-xml/) |
| Rules: claim numbering, references, antecedent basis, fees, margins | [ISO Schematron](https://schematron.com/) (compiled by SchXslt2) |
| Pipelines: check every record, pre-filing check | [XProc 3.0](https://xproc.org/) (XML Calabash 3) |
| Transformations | XSLT 3.0 (Saxon-HE), XSLT 1.0 (xsltproc), XQuery 3.1 (BaseX) |
| Information disclosure statement | USPTO IDS XML (`us-ids-v20.xsd`, form PTO/SB/08) |
| Word version for filing | the USPTO's DOCX template |
| Deadlines | iCalendar (RFC 5545) |

The XSLT, XQuery, Schematron and XProc files in `src/antecedent/xml/` do the real work. The Python
command finds the tools, runs them and reports what they found.

## Quick start

You need Python 3.11 or later, Java 25, `xmllint` and `xsltproc`. For PDFs you also need XeLaTeX.

```sh
git clone https://github.com/blind-dev-azhasys/antecedent && cd antecedent
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'           # or: pip install -e '.[search,dev]' to search online
scripts/install-tools.sh          # Saxon-HE 12.9, XML Calabash 3.1.4, BaseX 12.3 into .tools/ (checked by SHA-256)
scripts/fetch-schemas.sh          # WIPO's ST.96 V10_0 schemas into .schemas/ (checked by SHA-256)
antecedent doctor                 # shows which tool and schema folder will be used

# Try it on the made-up example (a lubricant for bicycle chains):
antecedent -w examples build
antecedent -w examples check
antecedent -w examples claims
antecedent -w examples pdf BIKE-1
antecedent -w examples prefiling BIKE-1
```

To start your own workspace:

```sh
mkdir my-patents && cd my-patents && git init
antecedent init WIDGET-1 --title "A widget"
$EDITOR widget-1/filing/specification.md
antecedent build && antecedent check && antecedent claims
```

## Workspace layout

A workspace is a folder with an `antecedent.xml` file that lists the applications:

```xml
<applications>
  <application id="BIKE-1" dir="bike-1"/>
  <application id="BIKE-2" dir="bike-2"/>
</applications>
```

An id is any `[A-Za-z0-9][A-Za-z0-9._-]*`. It is also the docket number on the papers. Each
application folder holds:

```
bike-1/
  filing/specification.md           the specification in Markdown (until the switch to master copy)
  filing/specification-as-filed.md  after `antecedent master`: the Markdown as filed
  filing/provenance.xml             W3C PROV-XML: where figures and numbers came from
  filing/family.xml                 ST.96 PatentFamily: later filings (antecedent family)
  filing/specification.pdf          filing papers, for the pre-filing check:
  filing/drawings.pdf                 the specification, the drawings and
  filing/cover-sheet-PTO-SB-16.pdf    the provisional cover sheet
  st96/BIKE-1.xml                   ST.96 ApplicationBody (made by antecedent build, or the master copy)
  st96/BIKE-1-bibliographic.xml     ST.96 BibliographicData (made by antecedent build)
  research/search-report.xml        ST.96 SearchReport
  research/raw/                     each search's answer as it came back
  research/prior-art/               cited patents' full text (antecedent search fetch)
```

Outputs go to `build/` in the workspace: `records.xml`, `prefiling.xml`, `latex/`, `docx/`,
`corpus/`, `ids/`, `basex/` and `deadlines.ics`.

The Markdown specification uses these conventions:

- `# TITLE`, then `## SECTION` headings: `CROSS-REFERENCE TO RELATED APPLICATIONS`,
  `TECHNICAL FIELD`, `BACKGROUND`, `SUMMARY`, `BRIEF DESCRIPTION OF THE DRAWINGS`,
  `DETAILED DESCRIPTION`, `CLAIMS` and `ABSTRACT`. Lower-level headings are kept.
- Paragraphs are numbered [0001], [0002] and so on. Tables and fenced code listings are kept, and
  listings get no number.
- Claims are `1. A ...`. References such as `claim 1`, `claims 2 or 3` and `claims 2 to 5` are
  linked, and a claim may refer only to earlier claims. Steps written on lines of their own
  become nested claim text.

See [`examples/bike-1/filing/specification.md`](examples/bike-1/filing/specification.md).

## Commands

Every command takes `-w/--workspace DIR` (default: the current folder). Most commands also take
application ids; without them, they act on every application in the manifest.

| Command | What it does |
|---|---|
| `antecedent init [ID]` | Makes a workspace, and optionally an application with a template specification. |
| `antecedent build [IDS]` | Markdown to ST.96 `ApplicationBody`, plus the ST.96 `BibliographicData` once a search report exists. |
| `antecedent check [IDS]` | Checks every record with WIPO's schemas, the Schematron rules and the claim wording (XProc: `records.xpl`). Writes JUnit-style `build/records.xml`. |
| `antecedent claims [IDS]` | Claim wording: antecedent basis ("the X" with no earlier "a X") and claim terms that are missing from the description. Exits 1 when it finds something. |
| `antecedent pdf [IDS] [--filing]` | Typesets the application with XeLaTeX in the 37 CFR 1.52 layout. `--filing` also copies it to `filing/specification.pdf`. |
| `antecedent docx [IDS]` | Writes the application as a DOCX on the USPTO's template, and checks it. |
| `antecedent corpus [IDS]` | Writes the workspace as one corpus: XML (xsltproc), JSON and a digest (BaseX). |
| `antecedent query XQUERY` | Loads the records into BaseX and runs an XQuery. |
| `antecedent search init/filed/run/fetch/assess/ids` | Prior-art searches recorded in an ST.96 search report: Google Patents and OpenAlex, full text, claim charts, and the IDS in the USPTO's XML. |
| `antecedent family add/list` | Records later filings (US non-provisional, PCT, national phase) as ST.96. |
| `antecedent deadlines` | Writes the filing deadlines as an iCalendar file, adjusted for weekends and US federal holidays. |
| `antecedent prefiling [IDS]` | Ready to file? Checks the records, the filing papers (cover sheet, page and sheet counts, margins, fees) and drawing numerals (XProc: `prefiling.xpl`). |
| `antecedent master ID` | After filing, makes `st96/ID.xml` the master copy. In git, it also tags the as-filed state. |
| `antecedent doctor` | Shows the tools and the schema folder that will be used. |

A typical sequence for one application:

```sh
antecedent build BIKE-1 && antecedent check BIKE-1 && antecedent claims BIKE-1
antecedent pdf BIKE-1 --filing          # then add drawings.pdf and the cover sheet to filing/
antecedent prefiling BIKE-1             # READY, with what to upload and pay
# ... file it, then:
antecedent search init BIKE-1 --cpc "B62J 31/00"
antecedent search filed BIKE-1 63/900,001 --date 2026-12-28
antecedent search run BIKE-1 google-patents "chain wax lubricant" --npl
antecedent search fetch BIKE-1 --all
antecedent search assess BIKE-1 assessment.xml
antecedent family add BIKE-1 US 19/900,001 --date 2027-12-20
antecedent search ids BIKE-1 && antecedent deadlines
```

## Confidentiality

**An unfiled application is a secret. If you disclose it, you may lose the right to patent it.**
Any text you type into a search engine, a translation service or a chatbot may be logged, stored or
used, and it can count as disclosure. Antecedent is built around that risk:

- **Nothing leaves your computer except `antecedent search run` and `antecedent search fetch`.**
  Every other command runs locally. The search sources (patent-client-agents for Google Patents,
  pyalex for OpenAlex) are optional extras: `pip install 'antecedent[search]'`.
- **Searches wait for the filing.** `search run` and `search fetch` refuse to run until the
  provisional's number and filing date are recorded (`antecedent search filed`). Pass
  `--before-filing` only if you accept the risk.
- **Queries are short keywords, never text from the application.** The search guard refuses any
  query that:
  - is longer than 12 words or 120 characters, or
  - repeats 5 or more consecutive words from the application: its Markdown source, the
    specification as filed or the ST.96 XML. The comparison ignores case and punctuation.

  The guard checks what you type. It cannot know what your words reveal. Use generic keywords
  ("chain wax lubricant"), not your invention's distinctive combination.
- `--replay FILE` records a saved answer instead of asking a server. The tests and the example
  use it.
- Every search is recorded, with its query, time, database and the number of results, in the
  ST.96 search report and in `research/raw/`. You can see exactly what was sent.

**Never commit unfiled drafts to a public repository, and never paste them into issues or pull
requests for this project.** Use made-up examples, like the bicycle-chain lubricant in `examples/`.
Keep your workspace in a separate, private repository.

## Requirements

| Need | For | How |
|---|---|---|
| Python ≥ 3.11 | everything | `pip install -e .` (pypdf, pypdfium2, python-docx, icalendar, holidays) |
| Java 25 | Saxon-HE, XML Calabash, BaseX | e.g. Temurin 25 |
| Saxon-HE 12.9, XML Calabash 3.1.4, BaseX 12.3 | XSLT 3.0, XProc, XQuery | `scripts/install-tools.sh` (into `.tools/`) |
| xmllint, xsltproc | schema validation, XSLT 1.0 | `apt-get install libxml2-utils xsltproc`; ship with macOS |
| WIPO ST.96 V10_0 schemas | validation | `scripts/fetch-schemas.sh` (into `.schemas/`, not redistributed here) |
| XeLaTeX (TeX Live), fvextra, titlesec | `antecedent pdf` | `apt-get install texlive-xetex texlive-latex-extra texlive-fonts-recommended fonts-dejavu fonts-texgyre`; MacTeX |
| patent-client-agents, pyalex | `antecedent search run/fetch` | `pip install 'antecedent[search]'` |

The tools are found in this order:

1. the environment variables `SAXON`, `XMLCALABASH`, `BASEX`, `XMLLINT`, `XSLTPROC` and `XELATEX`
   (each one a command, e.g. `SAXON="java -jar /opt/saxon/saxon-he-12.9.jar"`);
2. `$ANTECEDENT_TOOLS/bin`;
3. `.tools/bin` in the workspace or in this checkout;
4. `PATH`.

The schemas are found in `$ANTECEDENT_SCHEMAS`, in `.schemas/` or in `~/.cache/antecedent/schemas`.

PDF fonts:

- `--mainfont`, `ANTECEDENT_MAINFONT`: default TeX Gyre Termes, which TeX Live ships.
- `--monofont`, `ANTECEDENT_MONOFONT`: default DejaVu Sans Mono. If it is missing, Antecedent
  falls back to Menlo, then to Latin Modern Mono.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md). In short:

```sh
pip install -e '.[dev]' && pre-commit install
pytest -m "not e2e and not tools"   # pure Python, no external tools
pytest                              # everything: unit and end-to-end (needs the tools and schemas)
```

## License

Apache License 2.0; see [LICENSE](LICENSE). Third-party files are listed in [NOTICE](NOTICE):

- SchXslt2 (MIT licence);
- the W3C PROV-XML schemas (W3C Software and Document License);
- the USPTO's IDS schema, form, template and font list (works of the US government).
