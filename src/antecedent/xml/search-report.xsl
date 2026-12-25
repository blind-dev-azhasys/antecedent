<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Search reports in WIPO ST.96 V10_0 (pat:SearchReport), one per application, kept at
  <dir>/research/search-report.xml. XSLT 3.0; run with Saxon-HE 12 (antecedent search
  does this). Three uses:

  1. New report:   -it:new  app-xml=… docket=… given-name=… family-name=… cpc="G06F 16/00;…"
  2. Add a search: -s:report raw=<search result JSON written by antecedent search run> [cpc=…]
     Adds one pat:SearchedDatabase (source, query, counts, system, the citations it found)
     and a pat:ReferenceCitation for every document not already cited. Citations already in
     the report, with any assessment in them, are kept as they are.
  3. Filed:        -s:report application-number="63/123,456"

  Assessment is written into the report itself: in a pat:ReferenceCitation, add
    <pat:DocumentRelevanceBag><pat:DocumentRelevance>
      <pat:CitationCategoryCode>X</pat:CitationCategoryCode>
      <pat:RelatedClaimBag><pat:ClaimNumber>1</pat:ClaimNumber></pat:RelatedClaimBag>
    </pat:DocumentRelevance></pat:DocumentRelevanceBag>
  after the com:PatentCitation or com:NPLCitation (categories as in PCT AI section 505).
-->
<xsl:stylesheet version="3.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:map="http://www.w3.org/2005/xpath-functions/map"
  xmlns:array="http://www.w3.org/2005/xpath-functions/array"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
  xmlns:sr="urn:local:search-report"
  exclude-result-prefixes="xs map array sr">

  <xsl:output method="xml" indent="yes" encoding="UTF-8"/>
  <xsl:mode on-no-match="shallow-copy"/>

  <xsl:param name="raw" as="xs:string?"/>
  <xsl:param name="cpc" as="xs:string?"/>
  <xsl:param name="app-xml" as="xs:string?"/>
  <xsl:param name="docket" as="xs:string?"/>
  <xsl:param name="given-name" as="xs:string?"/>
  <xsl:param name="family-name" as="xs:string?"/>
  <xsl:param name="ipc-edition" as="xs:string" select="'2026.01'"/>
  <xsl:param name="application-number" as="xs:string?"/>
  <xsl:param name="filing-date" as="xs:string?"/>
  <xsl:param name="today" as="xs:string" select="format-date(current-date(), '[Y0001]-[M01]-[D01]')"/>

  <xsl:variable name="run" as="map(*)?" select="if ($raw) then json-doc($raw) else ()"/>
  <xsl:variable name="cpc-symbols" as="xs:string*"
    select="tokenize($cpc, ';') ! normalize-space(.)[. ne '']"/>

  <!-- ===== 1. A new report ===== -->
  <xsl:template name="new">
    <pat:SearchReport com:st96Version="V10_0" com:languageCode="en"
                      pat:searchKindCategory="National search">
      <pat:ApplicationIdentification>
        <com:IPOfficeCode>US</com:IPOfficeCode>
        <com:ApplicationNumber>
          <com:ApplicationNumberText>not yet filed</com:ApplicationNumberText>
        </com:ApplicationNumber>
        <com:ApplicantFileReference><xsl:value-of select="$docket"/></com:ApplicantFileReference>
      </pat:ApplicationIdentification>
      <pat:ApplicantBag>
        <pat:Applicant>
          <com:Contact>
            <com:Name>
              <com:PersonName>
                <com:PersonStructuredName>
                  <com:FirstName><xsl:value-of select="$given-name"/></com:FirstName>
                  <com:LastName><xsl:value-of select="$family-name"/></com:LastName>
                </com:PersonStructuredName>
              </com:PersonName>
            </com:Name>
          </com:Contact>
        </pat:Applicant>
      </pat:ApplicantBag>
      <pat:SearchCompleteDate><xsl:value-of select="$today"/></pat:SearchCompleteDate>
      <com:MailDate><xsl:value-of select="$today"/></com:MailDate>
      <pat:ReportBasis>
        <pat:LanguageBasis><pat:FilingLanguageIndicator>true</pat:FilingLanguageIndicator></pat:LanguageBasis>
      </pat:ReportBasis>
      <pat:EstablishedInventionTitle>
        <pat:InventionTitle com:languageCode="en">
          <xsl:value-of select="normalize-space((doc($app-xml)//pat:InventionTitle)[1])"/>
        </pat:InventionTitle>
      </pat:EstablishedInventionTitle>
      <pat:SearchData>
        <pat:PatentClassificationBag>
          <pat:CPCClassificationBag>
            <xsl:for-each select="$cpc-symbols">
              <pat:SearchFieldCPCSymbolText><xsl:value-of select="."/></pat:SearchFieldCPCSymbolText>
            </xsl:for-each>
          </pat:CPCClassificationBag>
        </pat:PatentClassificationBag>
        <pat:SearchFieldBag>
          <xsl:sequence select="sr:minimum-documentation($cpc-symbols)"/>
        </pat:SearchFieldBag>
      </pat:SearchData>
    </pat:SearchReport>
  </xsl:template>

  <!-- The IPC subclasses (first four characters of a CPC symbol) as minimum documentation. -->
  <xsl:function name="sr:minimum-documentation" as="element()*">
    <xsl:param name="symbols" as="xs:string*"/>
    <xsl:for-each select="distinct-values($symbols ! substring(replace(., '\s', ''), 1, 4))">
      <pat:SearchedMinimumDocumentation>
        <pat:IPCClassification>
          <com:Edition><xsl:value-of select="$ipc-edition"/></com:Edition>
          <pat:MainClassification><xsl:value-of select="."/></pat:MainClassification>
        </pat:IPCClassification>
      </pat:SearchedMinimumDocumentation>
    </xsl:for-each>
  </xsl:function>

  <!-- ===== 3. Filed: record the application number ===== -->
  <xsl:template match="com:ApplicationNumberText[$application-number]">
    <xsl:copy><xsl:value-of select="$application-number"/></xsl:copy>
  </xsl:template>

  <xsl:template match="pat:ApplicationIdentification[$filing-date]">
    <xsl:copy>
      <xsl:apply-templates select="@*, node() except pat:FilingDate"/>
      <pat:FilingDate><xsl:value-of select="$filing-date"/></pat:FilingDate>
    </xsl:copy>
  </xsl:template>

  <!-- ===== 2. Add a search ===== -->

  <!-- The citations this search found, in the order the source ranked them. -->
  <xsl:variable name="found" as="element(pat:ReferenceCitation)*">
    <xsl:if test="exists($run)">
      <xsl:for-each select="array:flatten($run?results)">
        <xsl:sequence select="sr:citation(., $run?source)"/>
      </xsl:for-each>
    </xsl:if>
  </xsl:variable>

  <xsl:variable name="existing" as="element(pat:ReferenceCitation)*"
    select="/pat:SearchReport/pat:SearchData/pat:ReferenceCitationBag/pat:ReferenceCitation"/>
  <xsl:variable name="next-number" as="xs:integer"
    select="max((0, $existing/@com:sequenceNumber ! xs:integer(.))) + 1"/>

  <!-- Documents not cited before, once each, numbered after the existing ones. -->
  <xsl:variable name="added" as="element(pat:ReferenceCitation)*">
    <xsl:variable name="known" select="$existing ! sr:key(.)"/>
    <xsl:for-each-group select="$found[not(sr:key(.) = $known)]" group-by="sr:key(.)">
      <xsl:apply-templates select="current-group()[1]" mode="number">
        <xsl:with-param name="n" select="$next-number + position() - 1"/>
      </xsl:apply-templates>
    </xsl:for-each-group>
  </xsl:variable>

  <xsl:template match="pat:ReferenceCitation" mode="number">
    <xsl:param name="n" as="xs:integer"/>
    <xsl:copy>
      <xsl:attribute name="com:sequenceNumber" select="$n"/>
      <xsl:copy-of select="@*, node()"/>
    </xsl:copy>
  </xsl:template>

  <xsl:template match="pat:SearchCompleteDate[exists($run)] | com:MailDate[exists($run)]">
    <xsl:copy><xsl:value-of select="$today"/></xsl:copy>
  </xsl:template>

  <xsl:template match="pat:CPCClassificationBag[exists($run)]">
    <xsl:variable name="have" select="pat:SearchFieldCPCSymbolText ! normalize-space(.)"/>
    <xsl:copy>
      <xsl:apply-templates select="@*, node()"/>
      <xsl:for-each select="$cpc-symbols[not(. = $have)]">
        <pat:SearchFieldCPCSymbolText><xsl:value-of select="."/></pat:SearchFieldCPCSymbolText>
      </xsl:for-each>
    </xsl:copy>
  </xsl:template>

  <xsl:template match="pat:SearchFieldBag[exists($run)]">
    <xsl:variable name="have" select="pat:SearchedMinimumDocumentation//pat:MainClassification ! string(.)"/>
    <xsl:variable name="all" select="$existing, $added"/>
    <xsl:copy>
      <xsl:apply-templates select="@*, pat:SearchedMinimumDocumentation"/>
      <xsl:sequence select="sr:minimum-documentation($cpc-symbols)
                            [not(.//pat:MainClassification = $have)]"/>
      <xsl:apply-templates select="pat:OtherDocumentation, pat:SearchedDatabase"/>
      <pat:SearchedDatabase>
        <pat:DatabaseName><xsl:value-of select="$run?database"/></pat:DatabaseName>
        <pat:DatabaseQueryText>
          <xsl:value-of select="string-join(($run?query,
              if (exists($run?cpc) and array:size($run?cpc) gt 0)
              then 'CPC: ' || string-join(array:flatten($run?cpc), ', ') else ()), '; ')
              || ' (run ' || $run?run_at || ')'"/>
        </pat:DatabaseQueryText>
        <pat:FoundDocumentQuantity><xsl:value-of select="$run?total"/></pat:FoundDocumentQuantity>
        <pat:ViewedDocumentQuantity><xsl:value-of select="count($found)"/></pat:ViewedDocumentQuantity>
        <pat:SearchSystemName><xsl:value-of select="$run?system"/></pat:SearchSystemName>
        <!-- The citations this search found, as space-separated sequence numbers. -->
        <xsl:if test="exists($found)">
          <pat:ReferenceCitationSequenceNumber>
            <xsl:value-of select="distinct-values($found ! sr:key(.)) ! (let $k := . return
                                  ($all[sr:key(.) = $k])[1]/@com:sequenceNumber)" separator=" "/>
          </pat:ReferenceCitationSequenceNumber>
        </xsl:if>
      </pat:SearchedDatabase>
      <xsl:apply-templates select="pat:SearchFieldText, pat:SearchTermBag"/>
    </xsl:copy>
  </xsl:template>

  <!-- Existing citations stay as they are; new ones follow. -->
  <xsl:template match="pat:ReferenceCitationBag[exists($run)]">
    <xsl:copy>
      <xsl:apply-templates select="@*, node()"/>
      <xsl:sequence select="$added"/>
    </xsl:copy>
  </xsl:template>

  <xsl:template match="pat:SearchData[exists($run)][not(pat:ReferenceCitationBag)]">
    <xsl:copy>
      <xsl:apply-templates select="@*, pat:PatentClassificationBag, pat:SearchFieldBag"/>
      <xsl:if test="exists($added)">
        <pat:ReferenceCitationBag><xsl:sequence select="$added"/></pat:ReferenceCitationBag>
      </xsl:if>
      <xsl:apply-templates select="* except (pat:PatentClassificationBag, pat:SearchFieldBag)"/>
    </xsl:copy>
  </xsl:template>

  <!-- ===== From one search result to one citation ===== -->

  <xsl:function name="sr:citation" as="element(pat:ReferenceCitation)?">
    <xsl:param name="r" as="map(*)"/>
    <xsl:param name="source" as="xs:string"/>
    <xsl:choose>
      <!-- Google Patents: a patent document -->
      <xsl:when test="$source = 'google-patents' and $r?result_type = 'patent'
                      and matches($r?publication_number, '^[A-Z]{2}.+[A-Z][0-9]?$')">
        <xsl:analyze-string select="$r?publication_number" regex="^([A-Z]{{2}})(.+?)([A-Z][0-9]?)$">
          <xsl:matching-substring>
            <pat:ReferenceCitation pat:citedPhaseCategory="Search" pat:citingPartyCategory="Applicant">
              <com:PatentCitation>
                <com:CitedPatentDocumentIdentification>
                  <com:IPOfficeCode><xsl:value-of select="regex-group(1)"/></com:IPOfficeCode>
                  <com:DocumentNumber><xsl:value-of select="regex-group(2)"/></com:DocumentNumber>
                  <com:PatentDocumentKindCode><xsl:value-of select="regex-group(3)"/></com:PatentDocumentKindCode>
                  <xsl:if test="$r?publication_date castable as xs:date">
                    <com:PatentDocumentDate><xsl:value-of select="$r?publication_date"/></com:PatentDocumentDate>
                  </xsl:if>
                </com:CitedPatentDocumentIdentification>
              </com:PatentCitation>
              <com:CommentText>
                <xsl:value-of select="string-join((normalize-space($r?title), $r?detail_url)[. ne ''], '. ')"/>
              </com:CommentText>
            </pat:ReferenceCitation>
          </xsl:matching-substring>
        </xsl:analyze-string>
      </xsl:when>
      <!-- Google Patents: a scholarly result -->
      <xsl:when test="$source = 'google-patents' and $r?result_type = 'scholar'">
        <pat:ReferenceCitation pat:citedPhaseCategory="Search" pat:citingPartyCategory="Applicant">
          <com:NPLCitation>
            <com:NPLCitationText>
              <xsl:value-of select="normalize-space($r?title)
                || (if ($r?publication_date) then ' (' || $r?publication_date || ')' else '')
                || '. ' || $r?detail_url"/>
            </com:NPLCitationText>
          </com:NPLCitation>
        </pat:ReferenceCitation>
      </xsl:when>
      <!-- OpenAlex: a scholarly work -->
      <xsl:when test="$source = 'openalex'">
        <xsl:variable name="authors" select="array:flatten($r?authorships) ! ?author?display_name"/>
        <xsl:variable name="venue" select="$r?primary_location?source?display_name"/>
        <xsl:variable name="b" select="$r?biblio"/>
        <pat:ReferenceCitation pat:citedPhaseCategory="Search" pat:citingPartyCategory="Applicant">
          <com:NPLCitation>
            <com:NPLCitationText>
              <xsl:value-of select="string-join((
                  string-join(subsequence($authors, 1, 3), ', ') || (if (count($authors) gt 3) then ' et al.' else ''),
                  normalize-space($r?display_name),
                  string-join(($venue,
                               if ($b?volume) then 'vol. ' || $b?volume else (),
                               if ($b?issue) then 'no. ' || $b?issue else (),
                               if ($b?first_page) then 'p. ' || $b?first_page
                                 || (if ($b?last_page) then '-' || $b?last_page else '') else ()), ', '),
                  string($r?publication_date),
                  ($r?doi, $r?id)[. ne ''][1]
                )[normalize-space(.) ne ''] ! replace(., '\.$', ''), '. ')"/>
            </com:NPLCitationText>
          </com:NPLCitation>
        </pat:ReferenceCitation>
      </xsl:when>
    </xsl:choose>
  </xsl:function>

  <!-- One key per document: office, number and kind for a patent; the DOI or address, else the
       wording, for other literature. -->
  <xsl:function name="sr:key" as="xs:string">
    <xsl:param name="c" as="element(pat:ReferenceCitation)"/>
    <xsl:variable name="p" select="$c/com:PatentCitation/com:CitedPatentDocumentIdentification"/>
    <xsl:variable name="t" select="string($c/com:NPLCitation/com:NPLCitationText)"/>
    <xsl:sequence select="
      if ($p) then string-join(($p/com:IPOfficeCode, $p/com:DocumentNumber, $p/com:PatentDocumentKindCode), ' ')
      else if (matches($t, 'https?://\S+$')) then lower-case(replace($t, '^.*(https?://\S+)$', '$1'))
      else lower-case(normalize-space($t))"/>
  </xsl:function>

</xsl:stylesheet>
