<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Lists claim-wording findings for one ST.96 application (functions in claim-terms.xsl):
    saxon -s:<dir>/st96/<id>.xml -xsl:claim-terms-list.xsl
  `antecedent claims` runs it for every application.
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:ct="urn:x-antecedent:claim-terms"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  exclude-result-prefixes="#all">
  <xsl:include href="claim-terms.xsl"/>
  <!-- Listing, when run on its own. -->
  <xsl:output method="text"/>
  <xsl:template match="/">
    <xsl:variable name="d" select="ct:description(.)"/>
    <xsl:for-each select="//pat:Claims/pat:Claim">
      <xsl:variable name="u" select="ct:unsupported(.)"/>
      <xsl:variable name="x" select="ct:undescribed(., $d)"/>
      <xsl:if test="exists($u) or exists($x)">
        <xsl:value-of select="'claim ' || normalize-space(pat:ClaimNumber)
                              || (if (exists($u)) then ': no antecedent for &quot;the ' || string-join($u, '&quot;, &quot;the ') || '&quot;' else '')
                              || (if (exists($x)) then (if (exists($u)) then ';' else ':') || ' not in the description: ' || string-join($x, '; ') else '')
                              || '&#10;'"/>
      </xsl:if>
    </xsl:for-each>
  </xsl:template>
</xsl:stylesheet>
