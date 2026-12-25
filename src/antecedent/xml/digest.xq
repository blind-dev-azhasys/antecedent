(: Copyright 2026 The Antecedent Authors
   SPDX-License-Identifier: Apache-2.0

   The portfolio digest: every application of the workspace in one compact read.
     basex -b corpus=/path/to/build/corpus/patents.xml -b workspace=/path/to/workspace/
           -o build/corpus/digest.xml digest.xq
   (antecedent corpus runs it.)

   For each application: title, abstract, outline (headings with the paragraph where
   each begins) and every claim. Then three indexes across the portfolio:
     shared-numbers    numbers stated in two or more applications, with where;
     cross-references  every sentence that refers to another application;
     definitions       every sentence that defines a term.
   Each index entry gives application and paragraph number (p/@n), so the full text
   is one lookup away in build/corpus/patents.xml or build/corpus/applications/<id>.xml.
   Where an application has a search report (<dir>/research/search-report.xml,
   antecedent search), its <prior-art> lists the searches run and every citation, the
   assessed ones first with their category (X, Y, A ...) and the claims they bear on. :)
declare namespace pat = 'http://www.wipo.int/standards/XMLSchema/ST96/Patent';
declare namespace com = 'http://www.wipo.int/standards/XMLSchema/ST96/Common';
declare option output:indent 'yes';
declare variable $corpus as xs:string external;
declare variable $workspace as xs:string external;
declare variable $manifest := doc(file:resolve-path('antecedent.xml', $workspace))/applications;

declare function local:where($l as element()*) as xs:string {
  string-join($l ! (map { 'Paragraph': '¶', 'Column': 'col.', 'Line': 'l.', 'Page': 'p.', 'Figure': 'fig.',
                          'Table': 'table', 'Computer listing': 'listing' }(@pat:passageLocationCategory)
                    || ' ' || normalize-space(.)), ' ')
};

declare function local:prior-art($id as xs:string) as element(prior-art)? {
  let $dir := string($manifest/application[@id = $id]/@dir)
  let $path := file:resolve-path($dir || '/research/search-report.xml', $workspace)
  where file:exists($path)
  let $r := doc($path)/pat:SearchReport
  let $cites := $r//pat:ReferenceCitation
  return
  <prior-art filed="{$r//com:ApplicationNumberText}" searches="{count($r//pat:SearchedDatabase)}"
             citations="{count($cites)}" assessed="{count($cites[pat:DocumentRelevanceBag])}">{
    for $s in $r//pat:SearchedDatabase
    return <search database="{$s/pat:DatabaseName}" found="{$s/pat:FoundDocumentQuantity}"
                   citations="{$s/pat:ReferenceCitationSequenceNumber}">{string($s/pat:DatabaseQueryText)}</search>,
    for $c in $cites
    let $rel := $c/pat:DocumentRelevanceBag/pat:DocumentRelevance
    let $p := $c/com:PatentCitation/com:CitedPatentDocumentIdentification
    order by empty($rel), xs:integer($c/@com:sequenceNumber)
    return <citation n="{$c/@com:sequenceNumber}">{
      if ($rel) then (attribute category { distinct-values($rel/pat:CitationCategoryCode) },
                      attribute claims { distinct-values($rel//pat:ClaimNumber) }) else (),
      if ($p) then string-join(($p/com:IPOfficeCode, $p/com:DocumentNumber, $p/com:PatentDocumentKindCode), ' ')
                   || (if ($p/com:PatentDocumentDate) then ' (' || $p/com:PatentDocumentDate || ')' else '')
                   || '. ' || $c/com:CommentText
      else normalize-space($c/com:NPLCitation),
      for $cp in $c/pat:CitedPassageBag/pat:CitedPassage
      let $pr := $cp/pat:PassageRelevanceBag/pat:PassageRelevance
      return <passage category="{distinct-values($pr/pat:CitationCategoryCode)}"
                      claims="{distinct-values($pr//pat:ClaimNumber)}">{
        string-join(($cp//pat:PassageRange ! (local:where(pat:PassageRangeStart/pat:PassageLocation)
                       || (if (pat:PassageRangeEnd) then ' to ' || local:where(pat:PassageRangeEnd/pat:PassageLocation) else '')),
                     $cp//pat:PassageRangeText ! normalize-space(.)), '; ')
      }</passage>
    }</citation>
  }</prior-art>
};

declare function local:sentences($p as element(p)) as xs:string* {
  tokenize(normalize-space(string-join($p/text(), '')), '(?<=[.;])\s+(?=[A-Z(])')
};

let $apps := doc($corpus)/patents/application
let $paras := $apps/description//p[@n][not(@kind = 'listing')]
let $sents := for $p in $paras, $s in local:sentences($p)
              return <s app="{$p/ancestor::application/@id}" p="{$p/@n}">{$s}</s>
return
<digest applications="{count($apps)}">{
  for $a in $apps
  return
  <application id="{$a/@id}" paragraphs="{$a/@paragraphs}" claims="{$a/@claims}">
    {$a/title, $a/abstract, local:prior-art($a/@id)}
    <cross-reference-statement>{
      string-join($a/description/heading[contains(., 'CROSS-REFERENCE')]/following-sibling::*[1][self::p], ' ')
    }</cross-reference-statement>
    <outline>{
      for $h in $a/description//heading
      let $sib := $h/following-sibling::p[@n][1]
      let $next := if ($sib) then $sib else ($h/following::p[@n])[1]
      return <heading level="{$h/@level}" from="{$next/@n}">{string($h)}</heading>
    }</outline>
    {$a/claims}
  </application>,

  <shared-numbers note="numbers with a thousands comma or a decimal point; 0.8 and 0.80 count as one; each mention with the words around it">{
    let $hits :=
      for $x in $sents
      let $s := string($x)
      for $m in analyze-string($s, '(^|[^\d.,])(\d{1,3}(,\d{3})+(\.\d+)?|\d+\.\d+)(?![\d-])')//*:match
      let $num := replace(string($m), '^[^\d]', '')
      let $key := replace(replace(replace($num, ',', ''), '(\.\d*?)0+$', '$1'), '\.$', '')
      return <hit key="{$key}" app="{$x/@app}" p="{$x/@p}">{
        if (string-length($s) le 320) then $s else substring($s, 1, 317) || '...'
      }</hit>
    for $h in $hits
    group by $key := string($h/@key)
    where count(distinct-values($h/@app)) ge 2
    order by count(distinct-values($h/@app)) descending, xs:double($key)
    return <number value="{$key}" applications="{distinct-values($h/@app)}">{
      $h ! <in app="{@app}" p="{@p}">{string(.)}</in>
    }</number>
  }</shared-numbers>,

  <cross-references>{
    for $x in $sents
    let $s := string($x)
    where matches($s, 'application of the (same )?inventor|co-pending|related application|separate application (of|on|describ)|another application (of|on|describ)', 'i')
    return <ref app="{$x/@app}" p="{$x/@p}">{$s}</ref>
  }</cross-references>,

  <definitions>{
    let $defs :=
      for $x in $sents
      let $s := string($x)
      where (contains($s, '"') or contains($s, '“') or contains(lower-case($s), 'as used') or contains(lower-case($s), 'defined as'))
        and matches($s, '^(An?|The) ["“][^"”]{1,60}["”],? (is|are|means)\b|["“][^"”]{1,60}["”],? (means|refers to|is defined as|denotes)|\bthe term ["“]|\b(is defined as|as used (here|herein|in this (description|disclosure)))\b', 'i')
      let $quoted := lower-case(replace(($s => analyze-string('["“][^"”]{1,60}["”]'))//*:match[1], '["“”]', ''))
      let $after := replace($s, '^.*?(as used (here|herein|in this [a-z ]+?),|is defined as)\s*', '', 'i')
      let $term := if ($quoted) then $quoted
                   else lower-case(substring(replace($after, '\s*(\(|\bmeans\b|\bis\b|,).*$', ''), 1, 60))
      return <def term="{$term}" app="{$x/@app}" p="{$x/@p}">{$s}</def>
    for $d in $defs
    group by $t := string($d/@term)
    order by count(distinct-values($d/@app)) descending, $t
    return <term name="{$t}" applications="{distinct-values($d/@app)}">{
      $d ! <def app="{@app}" p="{@p}">{string(.)}</def>
    }</term>
  }</definitions>
}</digest>
