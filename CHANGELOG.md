# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-25

First public release.

### Added

- `antecedent` command with these subcommands:
  - `init`, `build`, `check`, `claims`, `pdf`, `docx`, `corpus`, `query`;
  - `search` (`init`, `filed`, `run`, `fetch`, `assess`, `ids`);
  - `family`, `deadlines`, `prefiling`, `master`, `doctor`.
- Workspace manifest `antecedent.xml`, listing any number of applications by id and folder.
- Markdown to WIPO ST.96 `ApplicationBody`, with numbered paragraphs, tables, code listings,
  linked claim references (including multiple dependent claims) and claim steps on lines of
  their own.
- ST.96 `BibliographicData`, `SearchReport` and `PatentFamily` records, and W3C PROV-XML
  provenance.
- ISO Schematron rules (compiled by the vendored SchXslt2 1.11.3) for:
  - claim numbering and references, and antecedent basis;
  - the search report, the bibliographic data and pre-filing readiness.
- XProc 3.0 pipelines for checking every record and for the pre-filing check (XML Calabash 3.1.4).
- XeLaTeX typesetting in the 37 CFR 1.52 layout, with configurable fonts.
- DOCX on the USPTO's template, checked against the USPTO's supported fonts.
- Prior-art searches (Google Patents through patent-client-agents, OpenAlex through pyalex),
  recorded in ST.96, with a guard against sending application text and against searching before
  filing.
- Information disclosure statements as USPTO IDS XML, validated against `us-ids-v20.xsd`.
- Filing deadlines as iCalendar, adjusted for weekends and US federal holidays.
- `scripts/install-tools.sh` and `scripts/fetch-schemas.sh`, with SHA-256-pinned downloads.
- A made-up example workspace (BIKE-1, a lubricant for bicycle chains; BIKE-2, a chain brush),
  unit and end-to-end tests, CI, release workflow with build provenance attestations.

[Unreleased]: https://github.com/blind-dev-azhasys/antecedent/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/blind-dev-azhasys/antecedent/releases/tag/v0.1.0
