<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  ISO Schematron rules for filing a US provisional application, run on the facts that
  `antecedent prefiling-facts` gathers from the filing papers (prefiling.xpl runs both).
    role absent    the papers are not ready: fix before filing
    role="warning" worth a look; does not stop filing
    role="todo"    a step left for the inventor at filing (signature, date, payment)
  Sources: 37 CFR 1.16(d) and 1.16(s) with the USPTO fee schedule (fees effective
  19 January 2025, as listed on 24 December 2026; check the live schedule before paying);
  37 CFR 1.52(a) (paper and margins of the specification); 37 CFR 1.84(f), (g) and (t)
  (sheet size, margins and sheet numbers of drawings).
-->
<sch:schema xmlns:sch="http://purl.oclc.org/dsdl/schematron" queryBinding="xslt3">
  <sch:ns prefix="pat" uri="http://www.wipo.int/standards/XMLSchema/ST96/Patent"/>
  <sch:ns prefix="com" uri="http://www.wipo.int/standards/XMLSchema/ST96/Common"/>
  <sch:ns prefix="xs" uri="http://www.w3.org/2001/XMLSchema"/>

  <!-- Fees in US dollars: filing fee and size fee per 50 sheets (or part) over 100. -->
  <sch:let name="filing-fee" value="map { 'standard': 325, 'small': 130, 'micro': 65 }"/>
  <sch:let name="size-fee" value="map { 'standard': 450, 'small': 180, 'micro': 90 }"/>
  <sch:let name="slack" value="0.05"/>  <!-- cm, for measuring ink on a rendered page -->

  <sch:pattern id="papers">
    <sch:rule context="/filing[@missing]">
      <sch:assert test="false()">
        Filing papers missing from <sch:value-of select="@folder"/>/filing: <sch:value-of select="@missing"/>.</sch:assert>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="cover">
    <sch:rule context="/filing[not(@missing)]">
      <sch:let name="cover" value="cover/field"/>
      <sch:let name="entity" value="if ($cover[@name = 'micro-entity'] = 'ticked') then 'micro'
                                    else if ($cover[@name = 'small-entity'] = 'ticked') then 'small' else 'standard'"/>
      <sch:let name="spec" value="xs:integer(document[@role = 'specification']/@pages)"/>
      <sch:let name="drw" value="xs:integer((document[@role = 'drawings']/@pages, 0)[1])"/>
      <sch:let name="sheets" value="$spec + $drw"/>
      <sch:let name="units" value="if ($sheets le 100) then 0 else xs:integer(ceiling(($sheets - 100) div 50))"/>
      <sch:let name="fee" value="$filing-fee($entity) + $units * $size-fee($entity)"/>
      <sch:let name="stated" value="replace($cover[@name = 'fee'], '[$,\s]', '')"/>

      <sch:assert test="$cover[@name = 'pages'] = string($spec)">
        The cover sheet gives <sch:value-of select="$cover[@name = 'pages']"/> specification pages;
        specification.pdf has <sch:value-of select="$spec"/>.</sch:assert>
      <sch:assert test="$cover[@name = 'sheets'] = string($drw) or ($drw = 0 and normalize-space($cover[@name = 'sheets']) = '')">
        The cover sheet gives <sch:value-of select="$cover[@name = 'sheets']"/> drawing sheets;
        drawings.pdf has <sch:value-of select="$drw"/>.</sch:assert>
      <sch:assert test="$stated castable as xs:decimal and xs:decimal($stated) = $fee">
        The cover sheet's fee is <sch:value-of select="$cover[@name = 'fee']"/>; at the <sch:value-of select="$entity"/>-entity
        rate, <sch:value-of select="$sheets"/> sheets cost $<sch:value-of select="$fee"/>
        ($<sch:value-of select="$filing-fee($entity)"/> filing fee and <sch:value-of select="$units"/> size-fee
        unit<sch:value-of select="if ($units = 1) then '' else 's'"/> of $<sch:value-of select="$size-fee($entity)"/>).</sch:assert>
      <sch:let name="next-step" value="100 + 50 * $units + 1"/>
      <sch:report test="$next-step - $sheets le 3" role="warning">
        <sch:value-of select="$sheets"/> sheets: <sch:value-of select="$next-step - $sheets"/> more would add a size-fee unit
        ($<sch:value-of select="$size-fee($entity)"/>); recount after any change.</sch:report>
      <sch:report test="$entity = 'standard'" role="warning">
        Neither small nor micro entity is ticked, so the standard fee applies.</sch:report>

      <sch:assert test="normalize-space($cover[@name = 'title'])">The cover sheet has no title.</sch:assert>
      <sch:assert test="normalize-space($cover[@name = 'docket'])">The cover sheet has no docket number.</sch:assert>
      <sch:assert test="normalize-space($cover[@name = 'given-name']) and normalize-space($cover[@name = 'family-name'])">
        The cover sheet names no inventor.</sch:assert>
      <sch:assert test="normalize-space($cover[@name = 'residence'])">The cover sheet gives no residence for the inventor.</sch:assert>
      <sch:assert test="$cover[@name = 'specification-box'] = 'ticked'">The cover sheet does not tick "Specification".</sch:assert>
      <sch:assert test="$drw = 0 or $cover[@name = 'drawings-box'] = 'ticked'">The cover sheet does not tick "Drawing(s)".</sch:assert>
      <sch:assert test="$cover[@name = 'no-government-interest'] = 'ticked'" role="warning">
        The government-interest question is not answered "No".</sch:assert>

      <!-- The cover sheet and the ST.96 records say the same. -->
      <sch:let name="bib-uri" value="replace(@st96, '\.xml$', '-bibliographic.xml')"/>
      <sch:let name="bib" value="if (doc-available($bib-uri)) then doc($bib-uri) else ()"/>
      <sch:assert test="exists($bib)">No ST.96 bibliographic data at <sch:value-of select="$bib-uri"/> (run antecedent check).</sch:assert>
      <sch:assert test="empty($bib) or upper-case(normalize-space($cover[@name = 'title']))
                        = upper-case(normalize-space(($bib//pat:InventionTitle)[1]))">
        The cover sheet's title differs from the application's title.</sch:assert>
      <sch:assert test="empty($bib) or normalize-space($cover[@name = 'docket'])
                        = normalize-space(($bib//com:ApplicantFileReference)[1])">
        The cover sheet's docket differs from the application's.</sch:assert>
      <sch:assert test="empty($bib) or (normalize-space($cover[@name = 'given-name']) = normalize-space(($bib//pat:Inventor//com:FirstName)[1])
                        and normalize-space($cover[@name = 'family-name']) = normalize-space(($bib//pat:Inventor//com:LastName)[1]))">
        The inventor on the cover sheet differs from the bibliographic data.</sch:assert>

      <sch:report test="not(normalize-space($cover[@name = 'signature']))" role="todo">
        Sign the cover sheet (type /your name/ between slashes) and date it.</sch:report>
      <sch:report test="not($cover[@name = ('pay-check', 'pay-card', 'pay-deposit-account')] = 'ticked')" role="todo">
        Pay $<sch:value-of select="$fee"/> in Patent Center: fee code <sch:value-of select="map { 'standard': '1005', 'small': '2005', 'micro': '3005' }($entity)"/>
        ($<sch:value-of select="$filing-fee($entity)"/>)<sch:value-of select="if ($units gt 0) then ' and fee code ' || map { 'standard': '1085', 'small': '2085', 'micro': '3085' }($entity) || ' × ' || $units || ' ($' || $units * $size-fee($entity) || ')' else ''"/>.</sch:report>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="paper">
    <sch:rule context="page">
      <sch:let name="letter" value="abs(@width-cm - 21.59) le 0.1 and abs(@height-cm - 27.94) le 0.1"/>
      <sch:let name="a4" value="abs(@width-cm - 21.0) le 0.1 and abs(@height-cm - 29.7) le 0.1"/>
      <sch:assert test="$letter or $a4">
        <sch:value-of select="../@file"/> page <sch:value-of select="@n"/> is <sch:value-of select="@width-cm"/> × <sch:value-of select="@height-cm"/> cm,
        neither letter nor A4.</sch:assert>
      <sch:report test="@blank" role="warning"><sch:value-of select="../@file"/> page <sch:value-of select="@n"/> is blank.</sch:report>
      <sch:report test="@unmeasured"><sch:value-of select="../@file"/> page <sch:value-of select="@n"/> has text but could not
        be rendered to measure its margins; run the check again.</sch:report>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="specification-margins">
    <sch:rule context="document[@role = 'specification']/page[@top-cm]">
      <sch:assert test="@left-cm + $slack ge 2.5 and @top-cm + $slack ge 2.0 and @right-cm + $slack ge 2.0 and @bottom-cm + $slack ge 2.0">
        specification.pdf page <sch:value-of select="@n"/>: text reaches into the margin (left <sch:value-of select="@left-cm"/>,
        top <sch:value-of select="@top-cm"/>, right <sch:value-of select="@right-cm"/>, bottom <sch:value-of select="@bottom-cm"/> cm;
        at least 2.5 left and 2.0 elsewhere).</sch:assert>
    </sch:rule>
  </sch:pattern>

  <sch:pattern id="drawing-margins">
    <sch:rule context="document[@role = 'drawings']/page[@top-cm]">
      <sch:assert test="@top-cm + $slack ge 2.5 and @left-cm + $slack ge 2.5 and @right-cm + $slack ge 1.5 and @bottom-cm + $slack ge 1.0">
        drawings.pdf sheet <sch:value-of select="@n"/>: the drawing reaches into the margin (top <sch:value-of select="@top-cm"/>,
        left <sch:value-of select="@left-cm"/>, right <sch:value-of select="@right-cm"/>, bottom <sch:value-of select="@bottom-cm"/> cm;
        at least 2.5, 2.5, 1.5 and 1.0).</sch:assert>
      <sch:assert test="not(@sheet-number-top-cm) or @sheet-number-top-cm + $slack ge 2.5">
        drawings.pdf sheet <sch:value-of select="@n"/>: the sheet number is in the top margin.</sch:assert>
      <sch:assert test="not(@label-bottom-cm) or @label-bottom-cm + $slack ge 1.0">
        drawings.pdf sheet <sch:value-of select="@n"/>: the figure label is in the bottom margin.</sch:assert>
    </sch:rule>
    <sch:rule context="drawing-number">
      <sch:report test="true()" role="warning">
        drawings.pdf sheet <sch:value-of select="@sheet"/> shows <sch:value-of select="@value"/>, which the specification never mentions
        (fine for data in a table; a reference numeral must be described).</sch:report>
    </sch:rule>
  </sch:pattern>
</sch:schema>
