<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  ST.96 to a compact corpus, for reading, querying and indexing.

  Input: a list of applications, <applications><application id="…" href="…"/></applications>,
  each href pointing at an ST.96 application body (antecedent corpus writes the list from
  the workspace's antecedent.xml).
  Output: one <patents> document holding every application. With split=1 it
  also writes, by EXSLT exsl:document, one file per application into $out.

  wrap=N breaks prose at spaces into lines of at most about N characters, for tools that
  handle long lines poorly. Words and their order are unchanged; code listings keep their
  own lines. 0 (default) leaves lines whole.

  Run (xsltproc, XSLT 1.0 + EXSLT):
    xsltproc -o build/corpus/patents.xml corpus.xsl build/corpus/list.xml
    xsltproc -param split 1 -stringparam out "$PWD/build/corpus/applications/" \
      -o /dev/null corpus.xsl build/corpus/list.xml

  Namespaces are dropped; nothing in the text is changed. Paragraph numbers are
  those of specification.pdf; claim parents come from pat:ClaimReference.
-->
<xsl:stylesheet version="1.0"
    xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
    xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
    xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
    xmlns:tbl="http://www.oasis-open.org/tables/exchange/1.0"
    xmlns:exsl="http://exslt.org/common"
    xmlns:str="http://exslt.org/strings"
    extension-element-prefixes="exsl str"
    exclude-result-prefixes="pat com tbl exsl str">

  <xsl:output method="xml" encoding="UTF-8" indent="yes"/>
  <xsl:strip-space elements="*"/>
  <xsl:preserve-space elements="com:P pat:ClaimText com:Entry"/>

  <xsl:param name="out" select="'applications/'"/>
  <xsl:param name="split" select="0"/>
  <xsl:param name="wrap" select="0"/>

  <!-- The list of applications -->
  <xsl:template match="/applications">
    <patents count="{count(application)}">
      <xsl:for-each select="application">
        <xsl:variable name="app">
          <xsl:apply-templates select="document(@href, .)/pat:ApplicationBody">
            <xsl:with-param name="id" select="@id"/>
          </xsl:apply-templates>
        </xsl:variable>
        <xsl:copy-of select="$app"/>
        <xsl:if test="$split = 1">
          <exsl:document href="{$out}{@id}.xml" method="xml" encoding="UTF-8" indent="yes">
            <xsl:copy-of select="$app"/>
          </exsl:document>
        </xsl:if>
      </xsl:for-each>
    </patents>
  </xsl:template>

  <xsl:template match="pat:ApplicationBody">
    <xsl:param name="id"/>
    <xsl:variable name="claims" select="pat:Claims/pat:Claim"/>
    <application id="{$id}"
                 paragraphs="{count(.//com:P[@com:pNumber])}"
                 claims="{count($claims)}">
      <title><xsl:value-of select="normalize-space(pat:Description/pat:InventionTitle)"/></title>
      <abstract><xsl:apply-templates select="pat:Abstract/com:P/node()"/></abstract>
      <description>
        <xsl:apply-templates select="pat:Description/*[not(self::pat:InventionTitle)]"/>
      </description>
      <claims>
        <xsl:attribute name="independent">
          <xsl:for-each select="$claims[pat:ClaimTypeCategory = 'Independent']">
            <xsl:if test="position() &gt; 1"><xsl:text> </xsl:text></xsl:if>
            <xsl:value-of select="pat:ClaimNumber"/>
          </xsl:for-each>
        </xsl:attribute>
        <xsl:if test="pat:Claims/com:P">
          <xsl:attribute name="preamble"><xsl:value-of select="normalize-space(pat:Claims/com:P)"/></xsl:attribute>
        </xsl:if>
        <xsl:apply-templates select="$claims"/>
      </claims>
    </application>
  </xsl:template>

  <!-- Description sections: the ST.96 section becomes a named <section> -->
  <xsl:template match="pat:TechnicalField">        <section name="technical-field"><xsl:apply-templates/></section></xsl:template>
  <xsl:template match="pat:BackgroundArt">         <section name="background"><xsl:apply-templates/></section></xsl:template>
  <xsl:template match="pat:InventionSummary">      <section name="summary"><xsl:apply-templates/></section></xsl:template>
  <xsl:template match="pat:DrawingDescription">    <section name="drawings"><xsl:apply-templates/></section></xsl:template>
  <xsl:template match="pat:EmbodimentDescription"> <section name="detailed-description"><xsl:apply-templates/></section></xsl:template>

  <xsl:template match="com:Heading">
    <heading level="{substring(@com:headingLevelCode, 2)}"><xsl:value-of select="normalize-space(.)"/></heading>
  </xsl:template>

  <!-- A numbered paragraph keeps its number; an unnumbered one (listing, abstract) has none -->
  <xsl:template match="com:P">
    <p>
      <xsl:if test="@com:pNumber"><xsl:attribute name="n"><xsl:value-of select="@com:pNumber"/></xsl:attribute></xsl:if>
      <xsl:if test="com:Br"><xsl:attribute name="kind">listing</xsl:attribute></xsl:if>
      <xsl:apply-templates/>
    </p>
  </xsl:template>

  <xsl:template match="com:Br"><xsl:text>&#10;</xsl:text></xsl:template>

  <!-- Tables -->
  <xsl:template match="com:Table"><xsl:apply-templates/></xsl:template>
  <xsl:template match="com:IPOASISTable">
    <table n="{@com:tableNumber}"><xsl:apply-templates select=".//com:Row"/></table>
  </xsl:template>
  <xsl:template match="com:Row">
    <row>
      <xsl:if test="parent::com:TableHead"><xsl:attribute name="head">true</xsl:attribute></xsl:if>
      <xsl:for-each select="com:Entry"><cell><xsl:apply-templates/></cell></xsl:for-each>
    </row>
  </xsl:template>

  <!-- Claims: number, kind, parents and the whole text, nested steps on their own lines -->
  <xsl:template match="pat:Claim">
    <xsl:variable name="refs" select=".//pat:ClaimReference/@com:idrefs"/>
    <claim n="{pat:ClaimNumber}">
      <xsl:attribute name="kind">
        <xsl:choose>
          <xsl:when test="pat:ClaimTypeCategory = 'Independent'">independent</xsl:when>
          <xsl:otherwise>dependent</xsl:otherwise>
        </xsl:choose>
      </xsl:attribute>
      <xsl:variable name="parents">
        <xsl:for-each select="$refs">
          <xsl:for-each select="str:tokenize(., ' ')">
            <xsl:if test="position() &gt; 1"><xsl:text> </xsl:text></xsl:if>
            <xsl:value-of select="number(substring-after(., 'CLM-'))"/>
          </xsl:for-each>
          <xsl:if test="position() != last()"><xsl:text> </xsl:text></xsl:if>
        </xsl:for-each>
      </xsl:variable>
      <xsl:if test="$refs">
        <xsl:attribute name="parents">
          <xsl:choose>
            <!-- A list too long for one wrapped line: the claim text names the parents -->
            <xsl:when test="$wrap &gt; 0 and string-length($parents) &gt; 300">in-text</xsl:when>
            <xsl:otherwise><xsl:value-of select="$parents"/></xsl:otherwise>
          </xsl:choose>
        </xsl:attribute>
      </xsl:if>
      <xsl:if test="$wrap &gt; 0"><xsl:text>&#10;</xsl:text></xsl:if>
      <xsl:apply-templates select="pat:ClaimText"/>
    </claim>
  </xsl:template>

  <xsl:template match="pat:ClaimText">
    <xsl:if test="parent::pat:ClaimText"><xsl:text>&#10;</xsl:text></xsl:if>
    <xsl:apply-templates/>
  </xsl:template>

  <xsl:template match="pat:ClaimReference"><xsl:apply-templates/></xsl:template>

  <xsl:template match="text()">
    <xsl:choose>
      <xsl:when test="$wrap &gt; 0 and not(ancestor::com:P[com:Br])">
        <xsl:call-template name="wrap"><xsl:with-param name="s" select="."/></xsl:call-template>
      </xsl:when>
      <xsl:otherwise><xsl:value-of select="."/></xsl:otherwise>
    </xsl:choose>
  </xsl:template>

  <!-- Break $s at a space near its middle until each part fits $wrap; recursion is
       only as deep as log2 of the length. A part with no space to break at is kept. -->
  <xsl:template name="wrap">
    <xsl:param name="s"/>
    <xsl:variable name="half" select="floor(string-length($s) div 2)"/>
    <xsl:variable name="rest" select="substring($s, $half + 1)"/>
    <xsl:choose>
      <xsl:when test="string-length($s) &lt;= $wrap or not(contains($rest, ' '))">
        <xsl:value-of select="$s"/>
      </xsl:when>
      <xsl:otherwise>
        <xsl:call-template name="wrap">
          <xsl:with-param name="s" select="concat(substring($s, 1, $half), substring-before($rest, ' '))"/>
        </xsl:call-template>
        <xsl:text>&#10;</xsl:text>
        <xsl:call-template name="wrap">
          <xsl:with-param name="s" select="substring-after($rest, ' ')"/>
        </xsl:call-template>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:template>
</xsl:stylesheet>
