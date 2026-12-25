<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Checks every machine-readable record of the applications listed in a workspace's
  antecedent.xml (XProc 3.1, XML Calabash 3):
    <dir>/st96/<id>.xml                 WIPO ST.96 ApplicationBody    XML Schema, Schematron
    <dir>/st96/<id>-bibliographic.xml   WIPO ST.96 BibliographicData  XML Schema, Schematron
    <dir>/research/search-report.xml    WIPO ST.96 SearchReport       XML Schema, Schematron
    <dir>/filing/provenance.xml         W3C PROV-XML                  XML Schema
  The result is a JUnit XML report, one testsuite per application. XSD validation runs xmllint
  through p:os-exec, because XProc's p:validate-with-xml-schema needs Saxon EE; Schematron runs
  inside the pipeline (p:validate-with-schematron).

    xmlcalabash records.xpl workspace=file:///path/to/workspace/ schemas=file:///path/to/st96/
                [prov=file:///path/to/prov.xsd] [ids="BIKE-1 BIKE-2"] [xmllint=/usr/bin/xmllint]

  `antecedent check` runs it and summarises the result.
-->
<p:declare-step xmlns:p="http://www.w3.org/ns/xproc" xmlns:c="http://www.w3.org/ns/xproc-step"
  xmlns:svrl="http://purl.oclc.org/dsdl/svrl" xmlns:an="urn:x-antecedent:pipeline"
  version="3.1" name="records" type="an:records" exclude-inline-prefixes="#all">

  <p:output port="result" serialization="map{'indent': true()}"/>
  <!-- The workspace folder (a file URI ending in /), holding antecedent.xml. -->
  <p:option name="workspace" required="true"/>
  <!-- The folder of WIPO's flattened ST.96 V10_0 schemas (a file URI ending in /). -->
  <p:option name="schemas" required="true"/>
  <!-- W3C's PROV-XML schema, prov.xsd. -->
  <p:option name="prov" select="resolve-uri('schemas/prov/prov.xsd', static-base-uri())"/>
  <!-- The applications to check, by id, separated by spaces; empty for all. -->
  <p:option name="ids" select="''"/>
  <p:option name="xmllint" select="'xmllint'"/>

  <!-- One record: a file against its XML Schema and, if given, Schematron rules. -->
  <p:declare-step type="an:check" exclude-inline-prefixes="#all">
    <p:output port="result"/>
    <p:option name="app" required="true"/>
    <p:option name="label" required="true"/>
    <p:option name="file" required="true"/>
    <p:option name="xsd" required="true"/>
    <p:option name="sch" select="''"/>
    <p:option name="xmllint" select="'xmllint'"/>

    <p:choose>
      <p:when test="not(doc-available($file))">
        <p:identity>
          <p:with-input>
            <testcase classname="{$app}" name="{$label}"><skipped message="no record yet"/></testcase>
          </p:with-input>
        </p:identity>
      </p:when>
      <p:otherwise>
        <p:os-exec command="{$xmllint}" result-content-type="text/plain" error-content-type="text/plain"
                   failure-threshold="1000" name="xsd">
          <p:with-input port="source"><p:empty/></p:with-input>
          <p:with-option name="args"
            select="('--noout', '--schema', replace($xsd, '^file:/*', '/'), replace($file, '^file:/*', '/'))"/>
        </p:os-exec>
        <p:variable name="status" select="normalize-space(.)" pipe="exit-status@xsd"/>
        <p:variable name="xsd-errors" select="string(.)" pipe="error@xsd"/>
        <p:choose>
          <p:when test="$sch != ''">
            <p:load href="{$file}"/>
            <p:validate-with-schematron assert-valid="false" name="rules">
              <p:with-input port="schema" href="{$sch}"/>
            </p:validate-with-schematron>
            <p:identity><p:with-input pipe="report@rules"/></p:identity>
          </p:when>
          <p:otherwise>
            <p:identity><p:with-input><svrl:schematron-output/></p:with-input></p:identity>
          </p:otherwise>
        </p:choose>
        <p:variable name="rule-errors"
          select="string-join((//svrl:failed-assert | //svrl:successful-report)[not(@role = 'warning')]
                              ! normalize-space(svrl:text), '&#10;')"/>
        <p:variable name="warnings"
          select="string-join((//svrl:failed-assert | //svrl:successful-report)[@role = 'warning']
                              ! normalize-space(svrl:text), '&#10;')"/>
        <p:choose>
          <p:when test="$status ne '0'">
            <p:identity><p:with-input>
              <testcase classname="{$app}" name="{$label}"><failure message="fails its XML Schema">{$xsd-errors}</failure></testcase>
            </p:with-input></p:identity>
          </p:when>
          <p:when test="$rule-errors ne ''">
            <p:identity><p:with-input>
              <testcase classname="{$app}" name="{$label}"><failure message="fails its Schematron rules">{$rule-errors}</failure><system-out>{$warnings}</system-out></testcase>
            </p:with-input></p:identity>
          </p:when>
          <p:otherwise>
            <p:identity><p:with-input>
              <testcase classname="{$app}" name="{$label}"><system-out>{$warnings}</system-out></testcase>
            </p:with-input></p:identity>
          </p:otherwise>
        </p:choose>
      </p:otherwise>
    </p:choose>
  </p:declare-step>

  <p:variable name="rules" select="resolve-uri('./', static-base-uri())"/>
  <p:for-each>
    <p:with-input select="/applications/application[normalize-space($ids) eq '' or @id = tokenize($ids)]">
      <p:document href="{$workspace}antecedent.xml"/>
    </p:with-input>
    <p:output port="result"/>
    <p:variable name="id" select="string(/*/@id)"/>
    <p:variable name="dir" select="resolve-uri(string(/*/@dir) || '/', $workspace)"/>
    <an:check label="ST.96 application body" app="{$id}" file="{$dir}st96/{$id}.xml" xmllint="{$xmllint}"
              xsd="{$schemas}ApplicationBody_V10_0.xsd" sch="{$rules}application-body.sch" name="body"/>
    <an:check label="ST.96 bibliographic data" app="{$id}" file="{$dir}st96/{$id}-bibliographic.xml" xmllint="{$xmllint}"
              xsd="{$schemas}BibliographicData_V10_0.xsd" sch="{$rules}bibliographic.sch" name="biblio"/>
    <an:check label="ST.96 search report" app="{$id}" file="{$dir}research/search-report.xml" xmllint="{$xmllint}"
              xsd="{$schemas}SearchReport_V10_0.xsd" sch="{$rules}search-report.sch" name="report"/>
    <an:check label="W3C PROV-XML provenance" app="{$id}" file="{$dir}filing/provenance.xml" xmllint="{$xmllint}"
              xsd="{$prov}" name="prov"/>
    <p:wrap-sequence wrapper="testsuite">
      <p:with-input pipe="result@body result@biblio result@report result@prov"/>
    </p:wrap-sequence>
    <p:add-attribute attribute-name="name" attribute-value="{$id} records"/>
    <p:add-attribute attribute-name="tests" attribute-value="{count(/testsuite/testcase)}"/>
    <p:add-attribute attribute-name="failures" attribute-value="{count(/testsuite/testcase/failure)}"/>
  </p:for-each>

  <p:wrap-sequence wrapper="testsuites"/>
  <p:add-attribute attribute-name="name" attribute-value="records"/>
  <p:add-attribute attribute-name="tests" attribute-value="{count(//testcase)}"/>
  <p:add-attribute attribute-name="failures" attribute-value="{count(//failure)}"/>
</p:declare-step>
