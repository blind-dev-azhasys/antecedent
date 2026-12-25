<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  ISO Schematron rules for the ST.96 application bodies (<dir>/st96/<id>.xml): what
  WIPO's schema cannot check. Paragraphs and claims numbered in order from 1 (37 CFR 1.52(b)(6),
  1.75(f), 1.126); every claim reference points at an earlier claim (1.75(c)).
  Warnings (role="warning", found by rule in claim-terms.xsl, for a person to judge): "the X"
  with no antecedent (MPEP 2173.05(e)); claim terms the description never uses (37 CFR 1.75(d)(1)).
-->
<sch:schema xmlns:sch="http://purl.oclc.org/dsdl/schematron" queryBinding="xslt3"
            xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
  <sch:ns prefix="pat" uri="http://www.wipo.int/standards/XMLSchema/ST96/Patent"/>
  <sch:ns prefix="com" uri="http://www.wipo.int/standards/XMLSchema/ST96/Common"/>
  <sch:ns prefix="xs" uri="http://www.w3.org/2001/XMLSchema"/>
  <sch:ns prefix="ct" uri="urn:x-antecedent:claim-terms"/>
  <xsl:include href="claim-terms.xsl"/>

  <sch:pattern id="numbering">
    <sch:rule context="pat:Description">
      <sch:let name="n" value=".//com:P/@com:pNumber ! xs:integer(.)"/>
      <sch:let name="gap" value="(for $i in 1 to count($n) return if ($n[$i] ne $i) then $i else ())[1]"/>
      <sch:assert test="empty($gap)">
        Paragraph numbers break at [<sch:value-of select="format-integer($gap, '0001')"/>]:
        found [<sch:value-of select="format-integer($n[$gap], '0001')"/>].</sch:assert>
    </sch:rule>
    <sch:rule context="pat:Claims">
      <sch:let name="n" value="pat:Claim/pat:ClaimNumber ! xs:integer(normalize-space(.))"/>
      <sch:let name="gap" value="(for $i in 1 to count($n) return if ($n[$i] ne $i) then $i else ())[1]"/>
      <sch:assert test="empty($gap)">
        Claim numbers break at claim <sch:value-of select="$gap"/>: found <sch:value-of select="$n[$gap]"/>.</sch:assert>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="references">
    <sch:rule context="pat:ClaimReference">
      <sch:let name="here" value="ancestor::pat:Claim/@com:id"/>
      <sch:let name="ids" value="tokenize(@com:idrefs)"/>
      <sch:let name="claims" value="ancestor::pat:Claims/pat:Claim"/>
      <sch:assert test="every $id in $ids satisfies $claims[@com:id = $id]">
        Claim <sch:value-of select="normalize-space(ancestor::pat:Claim/pat:ClaimNumber)"/> refers to
        <sch:value-of select="$ids[not(. = $claims/@com:id)]"/>, which is not a claim.</sch:assert>
      <sch:assert test="every $id in $ids satisfies $claims[@com:id = $id] &lt;&lt; ancestor::pat:Claim">
        Claim <sch:value-of select="normalize-space(ancestor::pat:Claim/pat:ClaimNumber)"/> refers to a claim
        that does not come before it.</sch:assert>
    </sch:rule>
  </sch:pattern>
  <sch:pattern id="wording">
    <sch:let name="description" value="ct:description(/)"/>
    <sch:rule context="pat:Claims/pat:Claim">
      <sch:let name="n" value="normalize-space(pat:ClaimNumber)"/>
      <sch:let name="unsupported" value="ct:unsupported(.)"/>
      <sch:report test="exists($unsupported)" role="warning">
        Claim <sch:value-of select="$n"/>: no antecedent for "the <sch:value-of select="string-join($unsupported, '&quot;, &quot;the ')"/>".</sch:report>
      <sch:let name="undescribed" value="ct:undescribed(., $description)"/>
      <sch:report test="exists($undescribed)" role="warning">
        Claim <sch:value-of select="$n"/>: the description never uses "<sch:value-of select="string-join($undescribed, '&quot;, &quot;')"/>".</sch:report>
    </sch:rule>
  </sch:pattern>
</sch:schema>
