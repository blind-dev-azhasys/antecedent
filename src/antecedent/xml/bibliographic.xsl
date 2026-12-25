<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  WIPO ST.96 V10_0 bibliographic data (pat:BibliographicData) for one application, made from
  its search report (identification, docket, applicant and inventor names, recorded from the
  cover sheet when the report was created) and its ST.96 application body (title, claims).
  XSLT 3.0, Saxon-HE 12. `antecedent build` runs it:
    saxon -s:<dir>/research/search-report.xml -xsl:bibliographic.xsl
          -o:<dir>/st96/<id>-bibliographic.xml app-xml=<file URI of <dir>/st96/<id>.xml>
  Later filings claiming the provisional's date (filing/family.xml, written by
  `antecedent family add`) are
  copied in as pat:PatentFamily members; family-xml overrides where that file is looked for.
  Page counts and fees stay in the USPTO cover sheet's form fields; contact details are not
  copied anywhere.
-->
<xsl:stylesheet version="3.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
  exclude-result-prefixes="xs">

  <xsl:output method="xml" indent="yes" encoding="UTF-8"/>
  <xsl:param name="app-xml" as="xs:string"/>
  <xsl:param name="family-xml" as="xs:string" select="resolve-uri('../filing/family.xml', $app-xml)"/>

  <xsl:template match="/pat:SearchReport">
    <xsl:variable name="body" select="doc($app-xml)/pat:ApplicationBody"/>
    <xsl:variable name="name" select="pat:ApplicantBag/pat:Applicant[1]/com:Contact/com:Name"/>
    <pat:BibliographicData com:st96Version="V10_0" com:officeCode="US">
      <xsl:copy-of select="pat:ApplicationIdentification" copy-namespaces="no"/>
      <pat:InventionTitleBag>
        <pat:InventionTitle com:languageCode="en">
          <xsl:value-of select="normalize-space(($body//pat:InventionTitle)[1])"/>
        </pat:InventionTitle>
      </pat:InventionTitleBag>
      <pat:ClaimTotalQuantity><xsl:value-of select="count($body//pat:Claims/pat:Claim)"/></pat:ClaimTotalQuantity>
      <pat:PartyBag>
        <pat:ApplicantBag>
          <pat:Applicant com:sequenceNumber="1">
            <com:Contact><xsl:copy-of select="$name" copy-namespaces="no"/></com:Contact>
          </pat:Applicant>
        </pat:ApplicantBag>
        <pat:InventorBag>
          <pat:Inventor com:sequenceNumber="1">
            <com:Contact><xsl:copy-of select="$name" copy-namespaces="no"/></com:Contact>
          </pat:Inventor>
        </pat:InventorBag>
      </pat:PartyBag>
      <xsl:variable name="members" select="if (doc-available($family-xml))
                                           then doc($family-xml)/pat:PatentFamily/pat:PatentFamilyMember else ()"/>
      <xsl:if test="exists($members)">
        <pat:PatentFamily>
          <pat:PriorityApplication>
            <xsl:copy-of select="pat:ApplicationIdentification" copy-namespaces="no"/>
          </pat:PriorityApplication>
          <xsl:copy-of select="$members" copy-namespaces="no"/>
        </pat:PatentFamily>
      </xsl:if>
      <com:FilingLanguageCode>en</com:FilingLanguageCode>
    </pat:BibliographicData>
  </xsl:template>
</xsl:stylesheet>
