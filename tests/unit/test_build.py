# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Markdown to ST.96 (build.py). Pure Python: no external tools."""

import pytest

from antecedent.build import convert, ref_numbers, split_blocks
from conftest import EXAMPLES, NS

PAT = "{%s}" % NS["pat"]
COM = "{%s}" % NS["com"]


def body(md: str):
    tree, n = convert(md, "T-1")
    return tree.getroot(), n


def test_the_example_converts_with_numbered_paragraphs_and_claims():
    root, n = body((EXAMPLES / "bike-1/filing/specification.md").read_text(encoding="utf-8"))
    numbers = [p.get(COM + "pNumber") for p in root.iter(COM + "P") if p.get(COM + "pNumber")]
    assert numbers == [f"{i:04d}" for i in range(1, n + 1)]
    assert root.findtext("pat:Description/pat:InventionTitle", namespaces=NS) == "A LUBRICANT FOR BICYCLE CHAINS"
    claims = root.findall("pat:Claims/pat:Claim", NS)
    assert [c.findtext("pat:ClaimTypeCategory", namespaces=NS) for c in claims] == [
        "Independent",
        "Dependent",
        "Dependent",
        "Dependent",
        "Independent",
        "Dependent",
    ]
    multiple = claims[3].find(".//pat:ClaimReference", NS)
    assert multiple.get(COM + "idrefs") == "CLM-0002 CLM-0003" and multiple.text == "claim 2 or 3"
    steps = claims[4].findall("pat:ClaimText/pat:ClaimText", NS)
    assert [s.text.split()[0] for s in steps] == ["cleaning", "applying", "letting"]


def test_sections_tables_and_listings():
    root, _ = body("""# A TITLE

## CROSS-REFERENCE TO RELATED APPLICATIONS

Not applicable.

## DETAILED DESCRIPTION

### Parts

| Part | Size |
|---|---|
| bolt | 5 mm |

```
x = 1
    y = 2
```

Last paragraph.

## CLAIMS

1. A thing.

## ABSTRACT

A thing.
""")
    desc = root.find("pat:Description", NS)
    assert desc.find("com:Heading", NS).text == "CROSS-REFERENCE TO RELATED APPLICATIONS"
    emb = desc.find("pat:EmbodimentDescription", NS)
    assert [h.get(COM + "headingLevelCode") for h in emb.findall("com:Heading", NS)] == ["H2", "H3"]
    entries = [e.text for e in emb.iter(COM + "Entry")]
    assert entries == ["Part", "Size", "bolt", "5 mm"]
    listing = next(p for p in emb.findall("com:P", NS) if p.find("com:Br", NS) is not None)
    assert listing.text == "x = 1" and listing.find("com:Br", NS).tail == "    y = 2"
    assert listing.get(COM + "pNumber") is None
    assert root.findtext("pat:Abstract/com:P", namespaces=NS) == "A thing."


def test_claim_references():
    assert ref_numbers("claims 2 to 5 and 8 to 10") == [2, 3, 4, 5, 8, 9, 10]
    assert ref_numbers("claims 3, 5 or 7") == [3, 5, 7]
    with pytest.raises(ValueError, match="later or same"):
        body("## CLAIMS\n\n1. A thing.\n\n2. The thing of claim 3.\n")


def test_blank_lines_inside_a_listing_do_not_split_it():
    assert split_blocks("a\n\n```\none\n\ntwo\n```\n\nb") == ["a", "```\none\n\ntwo\n```", "b"]
