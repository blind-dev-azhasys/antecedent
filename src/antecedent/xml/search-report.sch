<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  ISO Schematron rules for the ST.96 search reports (<dir>/research/search-report.xml):
  the checks WIPO's XML schema cannot make. Compiled by SchXslt2 (vendor/schxslt2) and run with
  Saxon-HE (antecedent search), or by XML Calabash (antecedent check).
  role="warning" findings are reported and do not fail the check.
-->
<sch:schema xmlns:sch="http://purl.oclc.org/dsdl/schematron" queryBinding="xslt3">
  <sch:ns prefix="pat" uri="http://www.wipo.int/standards/XMLSchema/ST96/Patent"/>
  <sch:ns prefix="xs" uri="http://www.w3.org/2001/XMLSchema"/>
  <sch:ns prefix="com" uri="http://www.wipo.int/standards/XMLSchema/ST96/Common"/>

  <sch:pattern id="application">
    <sch:rule context="com:ApplicationNumberText">
      <sch:report test=". = 'not yet filed'" role="warning">
        The application is not filed yet. Searches send their queries to outside servers;
        antecedent search refuses them until the application number is recorded.</sch:report>
    </sch:rule>
    <sch:rule context="pat:ApplicationIdentification[com:ApplicationNumber/com:ApplicationNumberText != 'not yet filed']">
      <sch:assert test="pat:FilingDate castable as xs:date">
        The application number is recorded without its filing date (antecedent search filed … --date).</sch:assert>
    </sch:rule>
    <sch:rule context="com:ApplicantFileReference">
      <sch:let name="app" value="resolve-uri('../st96/' || normalize-space(.) || '.xml', base-uri(.))"/>
      <sch:assert test="doc-available($app)">
        No ST.96 application found for docket <sch:value-of select="."/> at <sch:value-of select="$app"/>.</sch:assert>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="citations">
    <sch:rule context="pat:ReferenceCitation">
      <sch:assert test="@com:sequenceNumber">Every citation has a sequence number.</sch:assert>
      <sch:assert test="count(../pat:ReferenceCitation[@com:sequenceNumber = current()/@com:sequenceNumber]) = 1">
        Citation number <sch:value-of select="@com:sequenceNumber"/> is used more than once.</sch:assert>
    </sch:rule>
    <sch:rule context="pat:SearchedDatabase/pat:ReferenceCitationSequenceNumber">
      <sch:let name="cited" value="//pat:ReferenceCitation/@com:sequenceNumber ! string(.)"/>
      <sch:let name="missing" value="tokenize(.)[not(. = $cited)]"/>
      <sch:assert test="empty($missing)">
        A search lists citation <sch:value-of select="$missing"/>, which is not in the report.</sch:assert>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="relevance">
    <!-- Categories as in PCT Administrative Instructions section 505 and WIPO ST.14. -->
    <sch:rule context="pat:DocumentRelevance | pat:PassageRelevance">
      <sch:assert test="not(pat:CitationCategoryCode = ('X', 'Y')) or pat:RelatedClaimBag/pat:ClaimNumber">
        Citation <sch:value-of select="ancestor::pat:ReferenceCitation/@com:sequenceNumber"/>:
        category <sch:value-of select="pat:CitationCategoryCode"/> must name the claims it bears on.</sch:assert>
      <sch:assert test="not(pat:CitationCategoryCode = ('P', 'D'))
                        or ../*/pat:CitationCategoryCode = ('X', 'Y', 'A')">
        Citation <sch:value-of select="ancestor::pat:ReferenceCitation/@com:sequenceNumber"/>:
        category <sch:value-of select="pat:CitationCategoryCode"/> goes with X, Y or A.</sch:assert>
    </sch:rule>
    <sch:rule context="pat:RelatedClaimBag/pat:ClaimNumber">
      <sch:let name="ref" value="/pat:SearchReport/pat:ApplicationIdentification/com:ApplicantFileReference"/>
      <sch:let name="app" value="resolve-uri('../st96/' || normalize-space($ref) || '.xml', base-uri(/))"/>
      <sch:let name="claims" value="if (doc-available($app)) then doc($app)//pat:Claim/pat:ClaimNumber ! normalize-space(.) else ()"/>
      <sch:assert test="normalize-space(.) = $claims">
        Citation <sch:value-of select="ancestor::pat:ReferenceCitation/@com:sequenceNumber"/>
        names claim <sch:value-of select="."/>, which <sch:value-of select="normalize-space($ref)"/> does not have.</sch:assert>
    </sch:rule>
    <sch:rule context="pat:CitedPassage">
      <sch:assert test="pat:PassageRelevanceBag/pat:PassageRelevance">
        Citation <sch:value-of select="ancestor::pat:ReferenceCitation/@com:sequenceNumber"/>:
        a cited passage says what it is relevant to (category and claims).</sch:assert>
      <sch:let name="doc" value="ancestor::pat:ReferenceCitation/pat:DocumentRelevanceBag/pat:DocumentRelevance/pat:CitationCategoryCode"/>
      <sch:assert test="every $c in .//pat:CitationCategoryCode satisfies $c = $doc">
        Citation <sch:value-of select="ancestor::pat:ReferenceCitation/@com:sequenceNumber"/>:
        a passage has category <sch:value-of select="(.//pat:CitationCategoryCode[not(. = $doc)])[1]"/>,
        which the citation's own relevance does not list.</sch:assert>
    </sch:rule>
  </sch:pattern>
</sch:schema>
