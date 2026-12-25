<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Information disclosure statement (37 CFR 1.97, 1.98) from an ST.96 search report, as the
  USPTO's own IDS XML: US-IDS v20, the data of form PTO/SB/08 (03-26), validated against the
  schema embedded in that form (vendor/uspto/us-ids-v20.xsd). Import a part into the form
  (vendor/uspto/sb0008pc-PTO-SB-08-03-26.pdf) in Adobe Acrobat, or type it into Patent
  Center's web IDS. An IDS is filed in the non-provisional (or national phase) application, not
  in the provisional. XSLT 3.0, Saxon-HE 12; run by antecedent search ids:

    saxon -s:<dir>/research/search-report.xml -xsl:ids.xsl
          out-dir=<directory URI> prior-art=<<dir>/research/prior-art/ URI>

  Every citation of the report is listed: a US patent (us-patent-cite), a US pre-grant
  publication (us-pub-appl-cite), a foreign patent document (us-foreign-document-cite) or
  non-patent literature (us-nplcit). The form takes 50 of each kind of patent document per
  statement, so longer lists go into several parts (<id>-ids-1.xml, -2 …).
  For a patent document the form needs its date and the name of its patentee or applicant: from
  the report, or else from the document fetched by antecedent search fetch (research/prior-art). A
  document with either missing is left out and named on the text output, which antecedent prints.
  Relevant passages come from the assessment (pat:CitedPassage).
-->
<xsl:stylesheet version="3.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:map="http://www.w3.org/2005/xpath-functions/map"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
  xmlns:ids="urn:x-antecedent:ids"
  exclude-result-prefixes="#all">

  <xsl:output method="text"/>
  <xsl:output name="ids" method="xml" indent="yes" encoding="UTF-8"/>

  <xsl:param name="out-dir" as="xs:string"/>
  <xsl:param name="prior-art" as="xs:string" select="''"/>
  <!-- The US application the statement is for; by default the first one recorded. -->
  <xsl:param name="application" as="xs:string" select="''"/>

  <xsl:variable name="per-part" select="50"/>

  <!-- The fetched documents, by citation sequence number (file names "<seq>-<number>.json"). -->
  <xsl:variable name="fetched" as="map(xs:string, map(*))" select="map:merge(
    if ($prior-art ne '') then
      for $u in uri-collection($prior-art || '?select=*.json')
      return map:entry(substring-before(tokenize($u, '/')[last()], '-'), json-doc($u))
    else ())"/>

  <xsl:function name="ids:yyyymmdd" as="xs:string?">
    <xsl:param name="d" as="xs:string?"/>
    <xsl:sequence select="if (matches($d, '^\d{4}-\d{2}-\d{2}')) then replace(substring($d, 1, 10), '-', '') else ()"/>
  </xsl:function>

  <!-- One citation as a map: kind (us-patent | us-pub | foreign | npl), and the form's fields. -->
  <xsl:function name="ids:entry" as="map(*)">
    <xsl:param name="c" as="element(pat:ReferenceCitation)"/>
    <xsl:variable name="seq" select="string($c/@com:sequenceNumber)"/>
    <xsl:variable name="id" select="$c/com:PatentCitation/com:CitedPatentDocumentIdentification"/>
    <xsl:variable name="j" select="$fetched($seq)"/>
    <xsl:choose>
      <xsl:when test="empty($id)">
        <xsl:sequence select="map{'kind': 'npl', 'seq': $seq,
          'text': normalize-space(replace(string-join(($c/com:NPLCitation/com:NPLCitationText,
                                               $c/com:PatentCitation/com:PatentCitationText), ' '), '&lt;[^&gt;]+&gt;', ''))}"/>
      </xsl:when>
      <xsl:otherwise>
        <xsl:variable name="office" select="string($id/com:IPOfficeCode)"/>
        <xsl:variable name="number" select="replace(string($id/com:DocumentNumber), '[\s,]|^US', '')"/>
        <xsl:variable name="pub" select="$office eq 'US' and matches($number, '^(19|20)\d{2}/?\d{7}$')"/>
        <xsl:variable name="inventor" select="if (exists($j)) then ($j?inventors?*)[1] else ()"/>
        <xsl:variable name="assignee" select="if (exists($j)) then $j?original_assignee[. ne 'Individual'] else ()"/>
        <xsl:sequence select="map{
          'kind': if ($office ne 'US') then 'foreign' else if ($pub) then 'us-pub' else 'us-patent',
          'seq': $seq, 'office': $office,
          'number': if ($pub) then replace($number, '/', '') else $number,
          'kind-code': string(($id/com:PatentDocumentKindCode, if (exists($j)) then $j?kind_code else ())[normalize-space()][1]),
          'date': ids:yyyymmdd(string(($id/com:PatentDocumentDate,
                     if (exists($j)) then ($j?grant_date[$pub eq false()], $j?publication_date) else ())[normalize-space()][1])),
          'name': string(($inventor ! tokenize(normalize-space(.), ' ')[last()], $assignee)[1]),
          'name-type': if (exists($inventor)) then 'natural' else 'legal',
          'portion': string-join(
             for $r in $c/pat:CitedPassageBag/pat:CitedPassage/pat:PassageRangeBag/pat:PassageRange
             return string-join(($r/pat:PassageRangeStart, $r/pat:PassageRangeEnd)
                       ! string-join(pat:PassageLocation ! ids:location(.), ', '), ' to '), '; ')}"/>
      </xsl:otherwise>
    </xsl:choose>
  </xsl:function>

  <xsl:function name="ids:location" as="xs:string">
    <xsl:param name="l" as="element(pat:PassageLocation)"/>
    <xsl:variable name="c" select="string($l/@pat:passageLocationCategory)"/>
    <xsl:sequence select="(map{'Column': 'col. ', 'Line': 'l. ', 'Page': 'p. ', 'Paragraph': 'para. ',
                              'Figure': 'fig. ', 'Table': 'table '}($c), lower-case($c) || ' ')[1] || normalize-space($l)"/>
  </xsl:function>

  <xsl:template match="/pat:SearchReport">
    <xsl:variable name="app" select="normalize-space(pat:ApplicationIdentification/com:ApplicantFileReference)"/>
    <xsl:variable name="bib-uri" select="resolve-uri('../st96/' || $app || '-bibliographic.xml', base-uri(.))"/>
    <xsl:variable name="bib" select="if (doc-available($bib-uri)) then doc($bib-uri)/pat:BibliographicData else ()"/>
    <xsl:variable name="us" select="($bib/pat:PatentFamily/pat:PatentFamilyMember/pat:ApplicationIdentification
                                     [com:IPOfficeCode = 'US'][pat:ApplicationFilingCategory = 'National']
                                     [$application = ('', com:ApplicationNumber/com:ApplicationNumberText)])[1]"/>
    <xsl:variable name="inventor" select="($bib/pat:PartyBag/pat:InventorBag/pat:Inventor, pat:ApplicantBag/pat:Applicant)[1]
                                          //com:PersonStructuredName"/>
    <xsl:variable name="entries" select=".//pat:ReferenceCitationBag/pat:ReferenceCitation ! ids:entry(.)"/>
    <xsl:variable name="complete" select="$entries[?kind eq 'npl' or (exists(?date) and ?name ne '')]"/>
    <xsl:variable name="missing" select="$entries[not(?kind eq 'npl' or (exists(?date) and ?name ne ''))]"/>
    <xsl:variable name="kinds" select="('us-patent', 'us-pub', 'foreign')"/>
    <xsl:variable name="parts" select="max((1, for $k in $kinds return
                                         xs:integer(ceiling(count($complete[?kind eq $k]) div $per-part))))"/>

    <xsl:for-each select="1 to $parts">
      <xsl:variable name="part" select="."/>
      <xsl:variable name="in" select="function($k) { let $all := $complete[?kind eq $k]
                                        return subsequence($all, ($part - 1) * $per-part + 1, $per-part) }"/>
      <xsl:result-document href="{$out-dir}/{$app}-ids-{$part}.xml" format="ids">
        <us-ids lang="EN" dtd-version="v20_EFSWeb" date-produced="20050902" file="" status="">
          <us-filing-info>
            <xsl:if test="exists($us)">
              <us-application-identification-info>
                <doc-number><xsl:value-of select="$us/com:ApplicationNumber/com:ApplicationNumberText"/></doc-number>
                <date><xsl:value-of select="ids:yyyymmdd($us/pat:FilingDate)"/></date>
              </us-application-identification-info>
            </xsl:if>
            <us-first-named-inventor>
              <name name-type="natural"><xsl:value-of select="normalize-space(string-join(($inventor/com:FirstName, $inventor/com:LastName), ' '))"/></name>
            </us-first-named-inventor>
            <invention-title id="title" lang="EN"><xsl:value-of select="normalize-space(($bib//pat:InventionTitle)[1])"/></invention-title>
            <file-reference-id><xsl:value-of select="($us/com:ApplicantFileReference, $app)[1]"/></file-reference-id>
          </us-filing-info>
          <xsl:for-each select="('us-patent', 'us-pub')">
            <xsl:variable name="rows" select="$in(.)"/>
            <xsl:if test="exists($rows)">
              <xsl:element name="{if (. eq 'us-patent') then 'us-patent-cite' else 'us-pub-appl-cite'}">
                <xsl:for-each select="$rows">
                  <us-doc-reference id="{if (?kind eq 'us-patent') then 'p' else 'a'}{?seq}" num="{?seq}" sequence="{?seq}">
                    <doc-number><xsl:value-of select="?number"/></doc-number>
                    <name name-type="{?name-type}"><xsl:value-of select="?name"/></name>
                    <xsl:if test="?kind-code ne ''"><kind><xsl:value-of select="substring(?kind-code, 1, 2)"/></kind></xsl:if>
                    <date><xsl:value-of select="?date"/></date>
                    <xsl:if test="?portion ne ''"><relevant-portion><xsl:value-of select="?portion"/></relevant-portion></xsl:if>
                  </us-doc-reference>
                </xsl:for-each>
              </xsl:element>
            </xsl:if>
          </xsl:for-each>
          <xsl:variable name="foreign" select="$in('foreign')"/>
          <xsl:if test="exists($foreign)">
            <us-foreign-document-cite>
              <xsl:for-each select="$foreign">
                <us-foreign-doc-reference id="f{?seq}" num="{?seq}" sequence="{?seq}" translation-attached="no">
                  <country><xsl:value-of select="?office"/></country>
                  <doc-number><xsl:value-of select="substring(?number, 1, 17)"/></doc-number>
                  <xsl:if test="?kind-code ne ''"><kind><xsl:value-of select="substring(?kind-code, 1, 2)"/></kind></xsl:if>
                  <name name-type="{?name-type}"><xsl:value-of select="?name"/></name>
                  <date><xsl:value-of select="?date"/></date>
                  <xsl:if test="?portion ne ''"><relevant-portion><xsl:value-of select="?portion"/></relevant-portion></xsl:if>
                </us-foreign-doc-reference>
              </xsl:for-each>
            </us-foreign-document-cite>
          </xsl:if>
          <xsl:if test="$part eq 1">
            <xsl:for-each select="$complete[?kind eq 'npl']">
              <us-nplcit id="n{?seq}" num="{?seq}" sequence="{?seq}" translation-attached="no">
                <text><xsl:value-of select="?text"/></text>
              </us-nplcit>
            </xsl:for-each>
          </xsl:if>
          <version-info>2.1</version-info>
          <clientversion>25.00121078</clientversion>
          <numofpages><xsl:value-of select="max((1, xs:integer(ceiling((count($in('us-patent')) + count($in('us-pub'))
                                                 + count($in('foreign')) + (if ($part eq 1) then count($complete[?kind eq 'npl']) else 0)) div 10))))"/></numofpages>
        </us-ids>
      </xsl:result-document>
    </xsl:for-each>

    <!-- Text output, printed by antecedent search ids. -->
    <xsl:value-of select="$app, 'information disclosure statement:', count($complete), 'of', count($entries),
                          'citations in', $parts, 'part(s):',
                          count($complete[?kind eq 'us-patent']), 'US patents,', count($complete[?kind eq 'us-pub']),
                          'US publications,', count($complete[?kind eq 'foreign']), 'foreign documents,',
                          count($complete[?kind eq 'npl']), 'non-patent literature.&#10;'"/>
    <xsl:if test="empty($us)">
      <xsl:text>NOTE no US non-provisional is recorded (antecedent family add … US …): an IDS is filed in it, not in the provisional; the application number is left out.&#10;</xsl:text>
    </xsl:if>
    <xsl:for-each select="$missing">
      <xsl:value-of select="'MISSING citation', ?seq, ?office, ?number, ':',
                            string-join((if (empty(?date)) then 'date' else (), if (?name eq '') then 'patentee or applicant' else ()), ' and '),
                            '(run antecedent search fetch, or record them in the report)&#10;'"/>
    </xsl:for-each>
    <xsl:for-each select="$complete[?kind eq 'npl'][not(matches(?text, '(1[89]|20)\d{2}'))]">
      <xsl:value-of select="'CHECK citation', ?seq, ': non-patent literature without a year; the form wants author, title, publication, date and pages&#10;'"/>
    </xsl:for-each>
  </xsl:template>
</xsl:stylesheet>
