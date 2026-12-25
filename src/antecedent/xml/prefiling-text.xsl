<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Plain-text summary of build/prefiling.xml (prefiling.xpl). XSLT 3.0.
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:svrl="http://purl.oclc.org/dsdl/svrl" xmlns:xs="http://www.w3.org/2001/XMLSchema"
  xmlns:an="urn:x-antecedent:pipeline" exclude-result-prefixes="#all">
  <xsl:output method="text"/>

  <!-- Document descriptions from the USPTO's Patent Center document description list
       (Document_Descriptions_List.xls, updated 27 April 2022), for a provisional (PROVSNL). -->
  <xsl:variable name="upload" select="map {
      'cover-sheet-PTO-SB-16.pdf': 'Provisional Cover Sheet (SB16)   [TR.PROV]',
      'specification.pdf':         'Specification                    [SPEC]',
      'drawings.pdf':              'Drawings-only black and white line drawings   [DRW]' }"/>

  <xsl:function name="an:findings" xmlns:an="urn:x-antecedent:pipeline" as="xs:string*">
    <xsl:param name="r" as="element()?"/>
    <xsl:param name="role" as="xs:string?"/>
    <xsl:sequence select="($r//svrl:failed-assert | $r//svrl:successful-report)
                          [string(@role) = string($role)] ! normalize-space(svrl:text)"/>
  </xsl:function>

  <xsl:template match="/" xmlns:an="urn:x-antecedent:pipeline">
    <xsl:variable name="apps" select="prefiling/app"/>
    <xsl:variable name="records" select="prefiling/testsuites"/>
    <xsl:variable name="ready" select="$apps[empty(an:findings(svrl:schematron-output, ''))]
                                       [let $id := @id return number($records/testsuite[@name = $id || ' records']/@failures) = 0]"/>
    <xsl:text>Pre-filing check, </xsl:text>
    <xsl:value-of select="format-dateTime(xs:dateTime(prefiling/@checked), '[D] [MNn] [Y], [H01]:[m01]')"/>
    <xsl:text>&#10;</xsl:text>
    <xsl:value-of select="count($ready) || ' of ' || count($apps) || ' applications ready to file.&#10;'"/>

    <xsl:for-each select="$apps">
      <xsl:variable name="f" select="filing"/>
      <xsl:variable name="r" select="svrl:schematron-output"/>
      <xsl:variable name="suite" select="$records/testsuite[@name = current()/@id || ' records']"/>
      <xsl:variable name="errors" select="an:findings($r, ''), $suite/testcase/failure ! (../@name || ': ' || normalize-space(.))"/>
      <xsl:text>&#10;</xsl:text>
      <xsl:value-of select="@id"/>
      <xsl:value-of select="if (empty($errors)) then '  READY' else '  NOT READY'"/>
      <xsl:text>&#10;  </xsl:text>
      <xsl:value-of select="(if ($f/@missing) then 'no filing papers yet'
        else $f/document[@role = 'specification']/@pages || ' specification pages, '
          || ($f/document[@role = 'drawings']/@pages, 0)[1] || ' drawing sheets; fee on the cover sheet $'
          || $f/cover/field[@name = 'fee'])
        || '; records ' || count($suite/testcase[not(failure | skipped)])
        || ' of ' || count($suite/testcase[not(skipped)]) || ' pass'
        || (if ($suite/testcase/skipped) then ' (' || count($suite/testcase/skipped) || ' not made yet)' else '')"/>
      <xsl:for-each select="$errors">
        <xsl:text>&#10;  MUST FIX  </xsl:text><xsl:value-of select="."/>
      </xsl:for-each>
      <xsl:for-each select="an:findings($r, 'warning'),
                            $suite/testcase/system-out ! tokenize(., '&#10;')[normalize-space()]
                              [not(starts-with(normalize-space(.), 'The application is not filed yet'))]">
        <xsl:text>&#10;  check     </xsl:text><xsl:value-of select="normalize-space(.)"/>
      </xsl:for-each>
      <xsl:for-each select="an:findings($r, 'todo')">
        <xsl:text>&#10;  at filing </xsl:text><xsl:value-of select="."/>
      </xsl:for-each>
      <xsl:text>&#10;  upload    (Patent Center, new provisional application) from </xsl:text>
      <xsl:value-of select="$f/@folder"/><xsl:text>/filing/</xsl:text>
      <xsl:for-each select="$f/cover/@file, $f/document/@file">
        <xsl:text>&#10;              </xsl:text>
        <xsl:value-of select="string(.) || string-join((1 to 30 - string-length(.)) ! ' ')"/>
        <xsl:value-of select="($upload(string(.)), '')[1]"/>
      </xsl:for-each>
      <xsl:text>&#10;</xsl:text>
    </xsl:for-each>
    <xsl:text>&#10;Full result: build/prefiling.xml&#10;</xsl:text>
  </xsl:template>
</xsl:stylesheet>
