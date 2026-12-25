<?xml version="1.0" encoding="UTF-8"?>
<!--
  Copyright 2026 The Antecedent Authors
  SPDX-License-Identifier: Apache-2.0

  Claim wording: functions included by application-body.sch (ISO Schematron) and by
  claim-terms-list.xsl, which lists the findings for one application:
    saxon -s:<dir>/st96/<id>.xml -xsl:claim-terms-list.xsl

  ct:unsupported($claim): each "the X" / "said X" in the claim whose X has no antecedent: X
    must occur earlier in the claim, or in every chain of claims it depends on, without "the"
    or "said" before it ("a X", "one or more X", a bare plural ...). Antecedent basis,
    MPEP 2173.05(e).
  ct:introduced($claim): the terms the claim introduces ("a X", "one or more X", ...).
  ct:undescribed($claim, $description): introduced terms the description never uses
    (support for claim terms, 37 CFR 1.75(d)(1)).

  Noun phrases are found by rule, not by a parser: a phrase runs from the word after the
  determiner to the first boundary word (preposition, conjunction, relative, verb, number)
  or punctuation, at most five words; a word ending -ed or -ing ends it unless it comes first.
  So the results are for a person to read, never changes to make blindly.
-->
<xsl:stylesheet version="3.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:ct="urn:x-antecedent:claim-terms"
  xmlns:pat="http://www.wipo.int/standards/XMLSchema/ST96/Patent"
  xmlns:com="http://www.wipo.int/standards/XMLSchema/ST96/Common"
  exclude-result-prefixes="#all">

  <xsl:variable name="ct:boundary" as="xs:string*" select="tokenize(
    'of to in on at by for from with without into onto over under between among through via per as than
     against within before after during until upon about across along around beyond except like near
     and or but nor whether if when where while so then
     that which who whom whose wherein whereby whereupon
     is are was were be been being has have had does do did can may might must shall should will would
     comprising comprises comprise including includes include consisting consists having
     not no each every any all both either neither such its their it they this these those there here
     one two three four five six seven eight nine ten
     a an the said
     only again also then further previously already still thereby thereof therein therefor therefrom
     exactly directly respectively instead together
     given made read ran held kept sent built found known shown taken written done seen chosen left
     lost paid told sold met run began begun cannot whatever whichever irrespective regardless less more
     towards toward none differ differs leave leaves return returns once otherwise twice')"/>
  <!-- Words that change which thing is meant: never dropped when matching. -->
  <xsl:variable name="ct:distinguishing" as="xs:string*" select="tokenize(
    'first second third fourth fifth sixth seventh eighth ninth tenth additional
     new previous next last final initial original')"/>
  <!-- "the X" that needs no antecedent. -->
  <xsl:variable name="ct:exempt" as="xs:string*" select="tokenize(
    'same|following|foregoing|like|other|one|former|latter|art|time|number|amount|extent|case|order|basis|way|end|form|manner|purpose|presence|absence|use|step|steps|operations|method|methods|system|systems|media|medium|first|second|higher|lower|greater|lesser|larger|smaller|earlier|later|earliest|latest|highest|lowest|most|least|front|rear|top|bottom|start|beginning|remainder|rest|next|future|past|present|means', '\|')"/>
  <xsl:variable name="ct:superlative" as="xs:string*" select="tokenize(
    'narrowest broadest highest lowest earliest latest largest smallest greatest longest shortest oldest
     newest nearest closest best worst fastest slowest strongest weakest deepest widest cheapest simplest')"/>
  <!-- Claim-form words the description need not use. -->
  <xsl:variable name="ct:generic" as="xs:string*" select="tokenize(
    'method methods system systems apparatus device medium media processor processors memory memories
     computer computers instructions storage')"/>
  <xsl:variable name="ct:quantifier" select="'(?:one or more|at least one|at least two|two or more|a plurality of|plurality of|a set of|a number of|any one of|one of|each of|any of|all of|some of) +'"/>

  <xsl:function name="ct:text" as="xs:string">
    <xsl:param name="claim" as="element(pat:Claim)"/>
    <xsl:sequence select="lower-case(normalize-space(string-join($claim/pat:ClaimText//text(), ' ')))
                          => replace('[;:,.()\[\]{}&quot;“”]', ' , ') => normalize-space()"/>
  </xsl:function>

  <xsl:function name="ct:singular" as="xs:string">
    <xsl:param name="w" as="xs:string"/>
    <xsl:sequence select="if (matches($w, '(ss|us|is)$')) then $w
                          else if (matches($w, '[^aeiou]ies$')) then replace($w, 'ies$', 'y')
                          else if (matches($w, '(ch|sh|x|ss)es$')) then replace($w, 'es$', '')
                          else replace($w, 's$', '')"/>
  </xsl:function>

  <!-- The phrase after a determiner: words up to a boundary, at most five. -->
  <xsl:function name="ct:phrase" as="xs:string*">
    <xsl:param name="words" as="xs:string*"/>
    <xsl:iterate select="$words">
      <xsl:param name="out" as="xs:string*" select="()"/>
      <xsl:on-completion select="$out"/>
      <xsl:choose>
        <xsl:when test=". = ($ct:boundary, ',') or not(matches(., '^[a-z][a-z0-9-]*$')) or count($out) eq 5
                        or (exists($out) and matches(., '(ed|ing)$') and not(contains(., '-'))
                            and not(every $w in $out satisfies matches($w, 'ed$')))">
          <xsl:break select="$out"/>
        </xsl:when>
        <xsl:otherwise>
          <xsl:next-iteration><xsl:with-param name="out" select="($out, .)"/></xsl:next-iteration>
        </xsl:otherwise>
      </xsl:choose>
    </xsl:iterate>
  </xsl:function>

  <!-- Does the word sequence $p occur in $before, not right after "the"/"said"? -->
  <xsl:function name="ct:occurs-indefinite" as="xs:boolean">
    <xsl:param name="p" as="xs:string"/>
    <xsl:param name="before" as="xs:string"/>
    <xsl:variable name="pieces" select="tokenize(' ' || $before || ' ', ' ' || $p || ' ')"/>
    <xsl:sequence select="some $piece in $pieces[position() lt last()]
                          satisfies not(replace($piece, '^.*\s(\S+)\s*$', '$1') = ('the', 'said')
                                        or matches($piece, '\s(the|said)\s+' || $ct:quantifier || '$'))"/>
  </xsl:function>

  <!-- Forms of a phrase that count as the same term: as written, singular/plural of the last
       word, and with leading describing words dropped (never distinguishing ones). -->
  <xsl:function name="ct:forms" as="xs:string*">
    <xsl:param name="p" as="xs:string*"/>
    <xsl:variable name="n" select="count($p)"/>
    <xsl:sequence select="distinct-values(
      for $i in 1 to $n
      return if (some $w in $p[position() lt $i] satisfies $w = $ct:distinguishing) then ()
             else let $rest := $p[position() ge $i],
                      $last := $rest[last()],
                      $head := $rest[position() lt last()]
                  return (string-join(($head, $last), ' '),
                          string-join(($head, ct:singular($last)), ' '),
                          string-join(($head, ct:singular($last) || 's'), ' '),
                          string-join(($head, replace(ct:singular($last), 'y$', 'ies')), ' ')))"/>
  </xsl:function>

  <!-- What may stand for a phrase: its forms; its first two or more words (the phrase may run on
       into a verb: "the wax layer covers"); without a last word that reads as a verb ending -s
       ("the pump stops"); without leading "same", "other", "respective", "corresponding". -->
  <xsl:function name="ct:candidates" as="xs:string*">
    <xsl:param name="p" as="xs:string*"/>
    <xsl:variable name="core" select="if ($p[1] = ('same', 'other', 'respective', 'corresponding', 'remaining', 'particular', 'given')
                                          and count($p) gt 1) then tail($p) else $p"/>
    <xsl:sequence select="distinct-values((
      ct:forms($core),
      for $k in 2 to count($core) - 1 return ct:forms(subsequence($core, 1, $k)),
      for $k in 2 to count($core) return
        if (matches($core[$k], '[^su]s$')) then ct:forms(subsequence($core, 1, $k - 1)) else ()))"/>
  </xsl:function>

  <!-- "the comparison" after "comparing", "the determination" after "determining". -->
  <xsl:function name="ct:nominal-basis" as="xs:boolean">
    <xsl:param name="p" as="xs:string*"/>
    <xsl:param name="before" as="xs:string"/>
    <xsl:variable name="w" select="$p[last()]"/>
    <xsl:variable name="stem" select="replace($w, '(ification|ation|ition|ison|tion|sion|ment|ance|ence|ure|al|e)s?$', '') => replace('e$', '')"/>
    <xsl:sequence select="count($p) eq 1 and $stem ne $w and string-length($stem) ge 4
                          and matches($before, ' ' || $stem || '[a-z]*(ing|ed|es|e|s)? ')"/>
  </xsl:function>

  <!-- The claims a claim depends on, each chain as text, nearest last. -->
  <xsl:function name="ct:chains" as="xs:string*">
    <xsl:param name="claim" as="element(pat:Claim)"/>
    <xsl:variable name="parents" select="$claim/ancestor::pat:Claims/pat:Claim
                                         [@com:id = tokenize(string-join($claim//pat:ClaimReference/@com:idrefs, ' '))]"/>
    <xsl:sequence select="if (empty($parents)) then ''
                          else for $p in $parents return string-join((ct:chains($p), ct:text($p)), ' , ')"/>
  </xsl:function>

  <xsl:function name="ct:unsupported" as="xs:string*">
    <xsl:param name="claim" as="element(pat:Claim)"/>
    <xsl:variable name="text" select="ct:text($claim)"/>
    <xsl:variable name="chains" select="ct:chains($claim)"/>
    <xsl:variable name="parts" as="xs:string*">
      <xsl:analyze-string select="' ' || $text" regex=" (?:the|said) +(?:{$ct:quantifier})?">
        <xsl:matching-substring><xsl:sequence select="'&#xE000;'"/></xsl:matching-substring>
        <xsl:non-matching-substring><xsl:sequence select="."/></xsl:non-matching-substring>
      </xsl:analyze-string>
    </xsl:variable>
    <xsl:variable name="joined" select="string-join($parts, '')"/>
    <xsl:variable name="segments" select="tokenize($joined, '&#xE000;')"/>
    <xsl:variable name="found" as="xs:string*">
      <xsl:for-each select="2 to count($segments)">
        <xsl:variable name="i" select="."/>
        <xsl:variable name="words" select="tokenize(normalize-space($segments[$i]), ' ')"/>
        <xsl:variable name="p" select="ct:phrase($words)"/>
        <xsl:variable name="phrase" select="string-join($p, ' ')"/>
        <!-- "the X of Y": X is a part or property of Y, which has its own antecedent
             (inherent basis, MPEP 2173.05(e)). -->
        <xsl:variable name="of" select="$words[count($p) + 1] = 'of'"/>
        <!-- "the X that …" is defined by its own clause; "the narrowest X" names one thing. -->
        <xsl:variable name="defined" select="$words[count($p) + 1] = 'that' or $p[1] = $ct:superlative"/>
        <!-- "the same X" compares; it needs no antecedent of its own. -->
        <xsl:if test="exists($p) and not($phrase = $ct:exempt) and not($p[1] = 'same') and not($of or $defined)">
          <xsl:variable name="before" select="string-join($segments[position() lt $i], ' ')"/>
          <!-- The phrase may run on into a verb ("the wax layer covers"): its first two or
               more words count too, never its first word alone. -->
          <xsl:variable name="candidates" select="ct:candidates($p)"/>
          <xsl:if test="not(every $chain in $chains satisfies
                          (some $f in $candidates satisfies ct:occurs-indefinite($f, $chain || ' , ' || $before))
                          or ct:nominal-basis($p, $chain || ' , ' || $before))">
            <xsl:sequence select="$phrase"/>
          </xsl:if>
        </xsl:if>
      </xsl:for-each>
    </xsl:variable>
    <xsl:sequence select="distinct-values($found)"/>
  </xsl:function>

  <xsl:function name="ct:introduced" as="xs:string*">
    <xsl:param name="claim" as="element(pat:Claim)"/>
    <xsl:variable name="segments" select="tokenize(' ' || ct:text($claim), ' (?:a|an|another|' || $ct:quantifier || ') +')"/>
    <xsl:variable name="found" as="xs:string*">
      <xsl:for-each select="subsequence($segments, 2)">
        <xsl:variable name="p" select="ct:phrase(tokenize(normalize-space(.), ' '))"/>
        <xsl:if test="exists($p)"><xsl:sequence select="string-join($p, ' ')"/></xsl:if>
      </xsl:for-each>
    </xsl:variable>
    <xsl:sequence select="distinct-values($found)"/>
  </xsl:function>

  <xsl:function name="ct:undescribed" as="xs:string*">
    <xsl:param name="claim" as="element(pat:Claim)"/>
    <xsl:param name="description" as="xs:string"/>
    <xsl:for-each select="ct:introduced($claim)">
      <xsl:variable name="p" select="tokenize(., ' ')"/>
      <xsl:variable name="tail" select="if (count($p) gt 2) then subsequence($p, count($p) - 1) else $p"/>
      <!-- Only terms of two or more words: single words are ordinary English. -->
      <xsl:variable name="core" select="$p[not(position() eq 1 and . = $ct:distinguishing)]"/>
      <xsl:if test="count($core) ge 2
                    and not(some $f in (ct:candidates($core), ct:forms($tail)) satisfies contains($description, ' ' || $f || ' '))">
        <xsl:sequence select="string(.)"/>
      </xsl:if>
    </xsl:for-each>
  </xsl:function>

  <xsl:function name="ct:description" as="xs:string">
    <xsl:param name="body" as="node()"/>
    <xsl:sequence select="' ' || (lower-case(normalize-space(string-join($body//pat:Description//text(), ' ')))
                          => replace('[;:,.()\[\]{}&quot;“”`*]', ' ') => normalize-space()) || ' '"/>
  </xsl:function>

</xsl:stylesheet>
