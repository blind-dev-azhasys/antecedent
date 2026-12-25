<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Records an assessment of cited documents in an ST.96 search report (XSLT 3.0, Saxon-HE).
  Run by:  antecedent search assess <id> assessment.xml

  The assessment is itself ST.96: a pat:ReferenceCitationBag holding, for each citation assessed,
  a pat:ReferenceCitation with the report's com:sequenceNumber and any of
    pat:DocumentRelevanceBag   category (X, Y, A, …) and the claims it bears on
    pat:CitedPassageBag        the passages relied on, each with its own category and claims:
                               this is the claim chart, passage by passage
    com:CommentText            the reasoning, element by element
  For example:

  <pat:ReferenceCitationBag xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
                            xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common">
    <pat:ReferenceCitation com:sequenceNumber="3">
      <pat:DocumentRelevanceBag><pat:DocumentRelevance>
        <pat:CitationCategoryCode>X</pat:CitationCategoryCode>
        <pat:RelatedClaimBag><pat:ClaimNumber>1</pat:ClaimNumber></pat:RelatedClaimBag>
      </pat:DocumentRelevance></pat:DocumentRelevanceBag>
      <pat:CitedPassageBag><pat:CitedPassage>
        <pat:PassageRangeBag><pat:PassageRange>
          <pat:PassageRangeStart>
            <pat:PassageLocation pat:passageLocationCategory="Paragraph">0042</pat:PassageLocation>
          </pat:PassageRangeStart>
          <pat:PassageRangeEnd>
            <pat:PassageLocation pat:passageLocationCategory="Paragraph">0051</pat:PassageLocation>
          </pat:PassageRangeEnd>
        </pat:PassageRange></pat:PassageRangeBag>
        <pat:PassageRelevanceBag><pat:PassageRelevance>
          <pat:CitationCategoryCode>X</pat:CitationCategoryCode>
          <pat:RelatedClaimBag><pat:ClaimNumber>1</pat:ClaimNumber></pat:RelatedClaimBag>
        </pat:PassageRelevance></pat:PassageRelevanceBag>
      </pat:CitedPassage></pat:CitedPassageBag>
      <com:CommentText>Claim 1: element (a) at [0042]; (b) at [0047]; (c) at [0051].</com:CommentText>
    </pat:ReferenceCitation>
  </pat:ReferenceCitationBag>

  What the assessment gives replaces what the report had; what it leaves out is kept. The note
  is added after the citation's existing note, dated, and replaces an earlier assessment note.
  The new report must still pass WIPO's schema and search-report.sch, or antecedent keeps the old.
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
  exclude-result-prefixes="xs">

  <xsl:param name="assessment" as="xs:string" required="yes"/>
  <xsl:param name="today" as="xs:string" select="format-date(current-date(), '[Y0001]-[M01]-[D01]')"/>
  <xsl:mode on-no-match="shallow-copy"/>

  <xsl:variable name="given" select="doc($assessment)//pat:ReferenceCitation"/>
  <xsl:variable name="marker" select="' Assessment of '"/>

  <xsl:template match="/">
    <xsl:variable name="known" select="//pat:ReferenceCitation/@com:sequenceNumber ! string(.)"/>
    <xsl:variable name="unknown" select="$given/@com:sequenceNumber[not(. = $known)]"/>
    <xsl:if test="exists($unknown)">
      <xsl:message terminate="yes">The assessment names citations not in the report: <xsl:value-of select="$unknown"/></xsl:message>
    </xsl:if>
    <xsl:if test="exists($given[not(@com:sequenceNumber)])">
      <xsl:message terminate="yes">Every assessed citation needs its com:sequenceNumber.</xsl:message>
    </xsl:if>
    <xsl:if test="empty($given)">
      <xsl:message terminate="yes">The assessment holds no pat:ReferenceCitation.</xsl:message>
    </xsl:if>
    <xsl:apply-templates/>
  </xsl:template>

  <xsl:template match="pat:ReferenceCitation[@com:sequenceNumber = $given/@com:sequenceNumber]">
    <xsl:variable name="new" select="$given[@com:sequenceNumber = current()/@com:sequenceNumber]"/>
    <xsl:if test="count($new) gt 1">
      <xsl:message terminate="yes">Citation <xsl:value-of select="@com:sequenceNumber"/> is assessed twice.</xsl:message>
    </xsl:if>
    <xsl:copy>
      <xsl:apply-templates select="@*, com:PatentCitation, com:NPLCitation"/>
      <xsl:copy-of select="($new/pat:DocumentRelevanceBag, pat:DocumentRelevanceBag)[1]" copy-namespaces="no"/>
      <xsl:copy-of select="($new/pat:CitedPassageBag, pat:CitedPassageBag)[1]" copy-namespaces="no"/>
      <xsl:apply-templates select="pat:PatentClassificationBag"/>
      <xsl:variable name="old" select="string(com:CommentText)"/>
      <xsl:variable name="kept" select="if (starts-with($old, substring($marker, 2))) then ''
                                         else if (contains($old, $marker)) then substring-before($old, $marker) else $old"/>
      <xsl:variable name="note" select="normalize-space($new/com:CommentText)"/>
      <xsl:choose>
        <xsl:when test="$note">
          <com:CommentText>
            <xsl:value-of select="normalize-space($kept) || (if (normalize-space($kept)) then ' ' else '')
                                  || substring($marker, 2) || $today || ': ' || $note"/>
          </com:CommentText>
        </xsl:when>
        <xsl:otherwise>
          <xsl:apply-templates select="com:CommentText"/>
        </xsl:otherwise>
      </xsl:choose>
    </xsl:copy>
  </xsl:template>
</xsl:stylesheet>
