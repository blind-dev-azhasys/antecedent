<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Schematron results (SVRL) as plain lines, or with count=errors the number of failures.
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:svrl="http://purl.oclc.org/dsdl/svrl">
  <xsl:output method="text"/>
  <xsl:param name="count" select="''"/>
  <xsl:template match="/">
    <xsl:variable name="errors" select="//svrl:failed-assert[not(@role = 'warning')]
                                        | //svrl:successful-report[not(@role = 'warning')]"/>
    <xsl:choose>
      <xsl:when test="$count = 'errors'"><xsl:value-of select="count($errors)"/></xsl:when>
      <xsl:otherwise>
        <xsl:for-each select="//svrl:failed-assert | //svrl:successful-report">
          <xsl:value-of select="'  ' || (if (@role = 'warning') then 'warning: ' else 'ERROR: ')
                                || normalize-space(svrl:text) || '&#10;'"/>
        </xsl:for-each>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
