<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Ready to file? (XProc 3.1, XML Calabash 3). For each application of the workspace:
    - every machine-readable record against its schema and rules (records.xpl);
    - the filing papers: facts gathered by `antecedent prefiling-facts` (Python: page counts,
      cover-sheet fields, where ink falls on every page), judged by prefiling.sch (pages and
      sheets against the cover sheet, the fee, margins, paper size, cover fields, numbers on the
      drawings that the specification never mentions);
    - what to upload in Patent Center and what is left to do at filing.
  Prints a plain-text summary; the full result (JUnit for the records, SVRL for the papers) is
  stored in <workspace>/build/prefiling.xml.

    xmlcalabash prefiling.xpl workspace=file:///path/to/workspace/ schemas=file:///path/to/st96/
                python=/path/to/python [ids="BIKE-1"] [xmllint=/usr/bin/xmllint]

  `antecedent prefiling` runs it.
-->
<p:declare-step xmlns:p="http://www.w3.org/ns/xproc" xmlns:an="urn:x-antecedent:pipeline"
  version="3.1" name="prefiling" exclude-inline-prefixes="#all">
  <p:import href="records.xpl"/>
  <p:output port="result" serialization="map{'method': 'text'}"/>
  <p:option name="workspace" required="true"/>
  <p:option name="schemas" required="true"/>
  <p:option name="prov" select="resolve-uri('schemas/prov/prov.xsd', static-base-uri())"/>
  <p:option name="ids" select="''"/>
  <p:option name="xmllint" select="'xmllint'"/>
  <!-- The Python that has Antecedent installed: it gathers the facts from the PDFs. -->
  <p:option name="python" select="'python3'"/>
  <p:option name="checked" select="string(current-dateTime())"/>

  <an:records name="records" workspace="{$workspace}" schemas="{$schemas}" prov="{$prov}"
              ids="{$ids}" xmllint="{$xmllint}"/>

  <p:for-each name="papers">
    <p:with-input select="/applications/application[normalize-space($ids) eq '' or @id = tokenize($ids)]">
      <p:document href="{$workspace}antecedent.xml"/>
    </p:with-input>
    <p:output port="result"/>
    <p:variable name="id" select="string(/*/@id)"/>
    <p:os-exec command="{$python}" result-content-type="application/xml" name="facts">
      <p:with-input port="source"><p:empty/></p:with-input>
      <p:with-option name="args"
        select="('-m', 'antecedent', 'prefiling-facts', '--workspace', replace($workspace, '^file:/*', '/'), $id)"/>
    </p:os-exec>
    <p:validate-with-schematron assert-valid="false" name="rules">
      <p:with-input port="schema" href="prefiling.sch"/>
    </p:validate-with-schematron>
    <p:wrap-sequence wrapper="app">
      <p:with-input pipe="result@facts report@rules"/>
    </p:wrap-sequence>
    <p:add-attribute attribute-name="id" attribute-value="{$id}"/>
  </p:for-each>

  <p:wrap-sequence wrapper="prefiling">
    <p:with-input pipe="result@records result@papers"/>
  </p:wrap-sequence>
  <p:add-attribute attribute-name="checked" attribute-value="{$checked}"/>
  <p:store href="{$workspace}build/prefiling.xml" serialization="map{'indent': true()}" name="store"/>

  <p:xslt>
    <p:with-input port="source" pipe="result@store"/>
    <p:with-input port="stylesheet" href="prefiling-text.xsl"/>
  </p:xslt>
</p:declare-step>
