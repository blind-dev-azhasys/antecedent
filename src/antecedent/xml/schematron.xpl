<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  The SVRL report of one ISO Schematron schema on one document, as XML Calabash runs it:
    xmlcalabash schematron.xpl doc=<file URI> schema=<file URI>
-->
<p:declare-step xmlns:p="http://www.w3.org/ns/xproc" version="3.1">
  <p:option name="doc" required="true"/>
  <p:option name="schema" required="true"/>
  <p:output port="result"/>
  <p:load href="{$doc}"/>
  <p:validate-with-schematron assert-valid="false" name="v">
    <p:with-input port="schema"><p:document href="{$schema}"/></p:with-input>
  </p:validate-with-schematron>
  <p:identity><p:with-input pipe="report@v"/></p:identity>
</p:declare-step>
