<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  ISO Schematron rules for the ST.96 bibliographic data (<dir>/st96/<id>-bibliographic.xml)
  beyond WIPO's schema: the later filings that claim the provisional's date (pat:PatentFamily,
  from filing/family.xml).
  - A later filing claims the provisional's date only if filed within 12 months of it
    (35 U.S.C. 119(e)(1); Paris Convention Art. 4C). The last day moves to the next business day
    when it falls on a weekend or holiday (35 U.S.C. 21(b)), so a filing up to 4 days late is a
    warning to check against the calendar from antecedent deadlines; later than that it is an error. Restoration within
    a further 2 months (37 CFR 1.78(b)) needs a petition: record it, then fix this by hand.
  - Once a PCT application is filed in time, a later national or regional filing is its national
    or regional phase: due 30 months from the provisional (PCT Art. 22, 39; 35 U.S.C. 371(b)), 31
    at the EPO (EPC Rule 159) and some other offices. Later than 31 months is an error; later than
    30 a warning, except at the EPO.
  - No later filing before the provisional; each number once.
-->
<sch:schema xmlns:sch="http://purl.oclc.org/dsdl/schematron" queryBinding="xslt3">
  <sch:ns prefix="pat" uri="http://www.wipo.int/standards/XMLSchema/ST96/Patent"/>
  <sch:ns prefix="com" uri="http://www.wipo.int/standards/XMLSchema/ST96/Common"/>
  <sch:ns prefix="xs" uri="http://www.w3.org/2001/XMLSchema"/>

  <sch:pattern id="family">
    <sch:rule context="pat:PatentFamily/pat:PatentFamilyMember/pat:ApplicationIdentification">
      <sch:let name="priority" value="xs:date(../../pat:PriorityApplication/pat:ApplicationIdentification/pat:FilingDate)"/>
      <sch:let name="filed" value="xs:date(pat:FilingDate)"/>
      <sch:let name="year" value="$priority + xs:yearMonthDuration('P12M')"/>
      <sch:let name="number" value="string(com:ApplicationNumber/com:ApplicationNumberText)"/>
      <sch:assert test="$filed ge $priority">
        <sch:value-of select="com:IPOfficeCode, $number"/> is dated <sch:value-of select="$filed"/>,
        before the provisional (<sch:value-of select="$priority"/>).</sch:assert>
      <sch:let name="pct" value="exists(../../pat:PatentFamilyMember/pat:ApplicationIdentification
                                   [pat:ApplicationFilingCategory = 'PCT'][xs:date(pat:FilingDate) le $year + xs:dayTimeDuration('P4D')])"/>
      <sch:let name="phase" value="$pct and pat:ApplicationFilingCategory ne 'PCT' and $filed gt $year + xs:dayTimeDuration('P4D')"/>
      <sch:let name="m30" value="$priority + xs:yearMonthDuration('P30M') + xs:dayTimeDuration('P4D')"/>
      <sch:let name="m31" value="$priority + xs:yearMonthDuration('P31M') + xs:dayTimeDuration('P4D')"/>
      <sch:assert test="$phase or $filed le $year + xs:dayTimeDuration('P4D')">
        <sch:value-of select="com:IPOfficeCode, $number"/> was filed <sch:value-of select="$filed"/>,
        more than 12 months after the provisional (<sch:value-of select="$priority"/>), and no PCT
        application was filed in time: it cannot claim the provisional's date without a granted
        petition (37 CFR 1.78(b)).</sch:assert>
      <sch:report test="not($phase) and $filed gt $year and $filed le $year + xs:dayTimeDuration('P4D')" role="warning">
        <sch:value-of select="com:IPOfficeCode, $number"/> was filed <sch:value-of select="$filed"/>,
        after <sch:value-of select="$year"/>: in time only if that day was a weekend or holiday
        (35 U.S.C. 21(b)); check the last day in build/deadlines.ics (antecedent deadlines).</sch:report>
      <sch:assert test="not($phase) or $filed le $m31">
        <sch:value-of select="com:IPOfficeCode, $number"/>, the PCT application's national or regional
        phase, was entered <sch:value-of select="$filed"/>, more than 31 months after the provisional
        (<sch:value-of select="$priority"/>).</sch:assert>
      <sch:report test="$phase and $filed gt $m30 and $filed le $m31 and com:IPOfficeCode ne 'EP'" role="warning">
        <sch:value-of select="com:IPOfficeCode, $number"/> entered the national phase
        <sch:value-of select="$filed"/>, after 30 months: check that this office allows 31.</sch:report>
      <sch:assert test="count(../../pat:PatentFamilyMember[pat:ApplicationIdentification/com:ApplicationNumber/com:ApplicationNumberText = $number]) eq 1">
        <sch:value-of select="$number"/> is recorded more than once.</sch:assert>
    </sch:rule>
  </sch:pattern>
</sch:schema>
