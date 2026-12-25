# USPTO files

These are works of the United States Government (17 U.S.C. 105), from uspto.gov:

| File | What it is | Used by |
|---|---|---|
| `us-ids-v20.xsd` | the schema of the USPTO's information disclosure statement XML (IDS v2.0) | `antecedent search ids` |
| `sb0008pc-PTO-SB-08-03-26.pdf` | form PTO/SB/08, Information Disclosure Statement by Applicant (for reference) | none: it shows which fields the IDS XML fills |
| `Initial-Filing-Template-August-2025.docx` | the USPTO's DOCX template for an initial filing | `antecedent docx` |
| `supported-fonts-March-2026.csv` | the fonts the USPTO supports in DOCX filings | `antecedent docx` |

Changes: the DOCX template's custom document properties (`docProps/custom.xml`, which held
the USPTO's document-management metadata) were removed, along with their entries in
`[Content_Types].xml` and `_rels/.rels`. Nothing else was changed.

When the USPTO publishes a new version, replace the file, update its name in
`src/antecedent/uspto_docx.py` or `src/antecedent/tools.py`, and run the tests.
