(: Copyright 2026 The Antecedent Authors
   SPDX-License-Identifier: Apache-2.0

   One line per application body in the database: claims, paragraphs, independent and
   multiple-dependent claims, dangling references. antecedent corpus runs it. :)
declare namespace pat = "http://www.wipo.int/standards/XMLSchema/ST96/Patent";
declare namespace com = "http://www.wipo.int/standards/XMLSchema/ST96/Common";
for $doc in db:get('antecedent', 'bodies')
let $claims := $doc//pat:Claims/pat:Claim
let $ids := $claims/@com:id/string()
let $refs := $claims//pat:ClaimReference
let $dangling := distinct-values($refs/@com:idrefs ! tokenize(.)[not(. = $ids)])
let $indep := $claims[pat:ClaimTypeCategory = 'Independent']/pat:ClaimNumber/string()
let $multi := $claims[count(tokenize(.//pat:ClaimReference[1]/@com:idrefs)) > 1]
return string-join((
  db:path($doc),
  'claims ' || count($claims),
  'paragraphs ' || count($doc//com:P[@com:pNumber]),
  'independent [' || string-join($indep, ' ') || ']',
  'multiple-dependent [' || string-join($multi ! (pat:ClaimNumber || '->' || count(tokenize(.//pat:ClaimReference[1]/@com:idrefs))), ' ') || ']',
  'dangling refs ' || count($dangling)), ' | ')
