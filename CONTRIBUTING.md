# Contributing to Antecedent

Thank you for helping. You can contribute by reporting a bug, fixing a rule, supporting another
office's forms or improving the documentation.

## The one rule: no unfiled patent text

**Never put real, unfiled patent material into this repository, an issue, a pull request, a test
fixture or a log you paste.** Publishing an invention before you file can destroy the right to
patent it. This applies to:

- application text and claims;
- figures;
- search queries made from a draft;
- docket numbers of real applications;
- inventor names and addresses.

Use made-up material instead. Base it on the bicycle-chain examples in `examples/` and
`tests/fixtures/`, or invent your own (a bottle opener, a garden hose, …). The issue and pull
request templates ask you to confirm this.

Reviewers will close a pull request that seems to contain real unfiled material and ask you to
rewrite your branch's history. Gitleaks checks every push for secrets, but no tool can recognise
an invention. Only you can.

## Development setup

You need Python 3.11 or later, Java 25 (for example Temurin 25), and `xmllint` and `xsltproc` from
libxml2 and libxslt. For the PDF test you also need TeX Live with XeLaTeX:

- Debian or Ubuntu: `apt-get install libxml2-utils xsltproc texlive-xetex texlive-latex-extra texlive-fonts-recommended fonts-dejavu fonts-texgyre`
- macOS: xmllint and xsltproc ship with the system; install MacTeX for XeLaTeX.

```sh
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
scripts/install-tools.sh      # Saxon-HE, XML Calabash, BaseX into .tools/ (pinned, SHA-256 checked)
scripts/fetch-schemas.sh      # WIPO ST.96 schemas into .schemas/ (pinned, SHA-256 checked)
pre-commit install
antecedent doctor
```

## Tests

```sh
pytest -m "not e2e and not tools"   # pure Python: seconds, no external tools
pytest tests/unit                   # unit tests, including those that run Saxon, Calabash, BaseX
pytest tests/e2e                    # the whole workflow on a copy of examples/ (a few minutes)
pytest                              # everything
```

- Tests marked `tools` or `e2e` are skipped, with the reason, when a tool or the schemas are
  missing. The PDF test is skipped when XeLaTeX is missing.
- No test may use the network. Search sources are replaced by fakes (`monkeypatch`) or by
  recorded answers (`--replay`, `examples/recorded/`). Recorded answers are made up too.
- Every new rule needs a test that shows the rule firing on a made-up fixture.
- Set `ANTECEDENT_E2E_OUTPUT=some/folder` to keep the end-to-end outputs (PDF, DOCX, corpus,
  calendar, IDS) for inspection.

If you change `examples/bike-1/filing/specification.md`, remake the example's filing papers:

```sh
TZ=UTC SOURCE_DATE_EPOCH=1798416000 FORCE_SOURCE_DATE=1 \
  antecedent -w examples pdf BIKE-1 --filing --monofont lmmono10-regular.otf
python scripts/make-example-papers.py
antecedent -w examples prefiling BIKE-1     # must say READY
```

## Style

- **Python** is formatted and linted by `ruff` (`ruff check . && ruff format --check .`), with a
  line length of 120. Keep the modules thin: when something can be expressed as XSLT, XQuery,
  Schematron or XProc on the standard records, put it there, under `src/antecedent/xml/`.
- **XML files** must be well-formed (`pre-commit` checks this). Each one starts with the copyright
  and SPDX header. Schematron messages are written for a person: say what is wrong and how to
  fix it.
- **Messages and documentation** use plain, short sentences.
- Every new file carries:

  ```
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0
  ```

## Pre-commit

`pre-commit install` runs these hooks before each commit:

- gitleaks;
- ruff;
- trailing whitespace and end of file;
- YAML and XML checks;
- the pure-Python unit tests.

To run them on everything: `pre-commit run --all-files`.

## Pull requests

1. Fork, and branch from `main`.
2. Keep each change focused, with tests. Run `pytest` and `pre-commit run --all-files`.
3. Add a line to `CHANGELOG.md` under "Unreleased".
4. Open the pull request and fill in the template.

### Licensing of contributions

Antecedent is licensed under the Apache License 2.0. Under section 5 of that licence, anything
you intentionally submit for inclusion is under the same licence, with no further terms. There is
no CLA.

Please sign off your commits (`git commit -s`) to certify the
[Developer Certificate of Origin](https://developercertificate.org/): that you wrote the change,
or otherwise have the right to submit it under the project's licence.

Do not add third-party files without recording them in `NOTICE` with their licence. Do not add the
WIPO ST.96 schemas to the repository. `scripts/fetch-schemas.sh` downloads them.

## Releases (maintainers)

1. Update `__version__` in `src/antecedent/__init__.py` and move the "Unreleased" entries in
   `CHANGELOG.md` under the new version.
2. Tag and push: `git tag -s v0.2.0 -m v0.2.0 && git push origin v0.2.0`.
3. `.github/workflows/release.yml` then:
   - runs the tests;
   - builds the sdist and the wheel;
   - attests their build provenance (`actions/attest-build-provenance`);
   - creates a GitHub Release with the files and generated notes.

### Publishing to PyPI (optional)

The release workflow has a `pypi` job. It is off until you turn it on, and it needs no secrets,
because it uses [trusted publishing](https://docs.pypi.org/trusted-publishers/):

1. On PyPI, add a trusted publisher for the project:
   - owner and repository: this GitHub repository;
   - workflow: `release.yml`;
   - environment: `pypi`.
2. In the GitHub repository settings, create an environment named `pypi`. Optionally, require
   reviewers for it.
3. Set the repository variable `PUBLISH_TO_PYPI` to `true` (Settings → Secrets and variables →
   Actions → Variables).

The next tag then also publishes the release's files to PyPI.

## Reporting security issues

Do not open a public issue. See [SECURITY.md](SECURITY.md).
