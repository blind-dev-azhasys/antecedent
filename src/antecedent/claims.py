# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
"""Claim wording (claim-terms.xsl, by claim-terms-list.xsl):
  - "the X" or "said X" with no antecedent in the claim or in every chain of claims it depends
    on (antecedent basis, MPEP 2173.05(e));
  - claim terms of two or more words that the description never uses (37 CFR 1.75(d)(1)).
The rules know the usual exceptions (inherent "the X of Y", "the same X", superlatives, a noun
made from an earlier step such as "the comparison" after "comparing"). What they flag may still
be fine: the decision on any change to a claim is the inventor's or the attorney's.
"""

from __future__ import annotations

from antecedent import tools
from antecedent.workspace import Application


def findings(app: Application) -> list[str]:
    if not app.st96.exists():
        return []
    out = tools.xslt(app.st96, "claim-terms-list.xsl")
    return [ln for ln in out.splitlines() if ln.strip()]
