(: Copyright 2026 The Antecedent Authors
   SPDX-License-Identifier: Apache-2.0

   The corpus XML (made by corpus.xsl) as JSON, with BaseX's JSON serializer.
     basex -b corpus=/path/to/build/corpus/patents.xml -o build/corpus/patents.json corpus-json.xq
   Paragraph numbers are those of the specification; claim parents are numbers. :)
declare option output:method 'json';
declare option output:indent 'yes';
declare variable $corpus as xs:string external;

declare function local:block($e as element()) as map(*) {
  typeswitch ($e)
    case element(heading) return map { 'heading': string($e), 'level': xs:integer($e/@level) }
    case element(table) return map {
      'table': array { for $r in $e/row return array { $r/cell ! string(.) } },
      'head_rows': count($e/row[@head = 'true'])
    }
    default return map:merge((
      map { 'text': string-join($e/text(), '') },
      if ($e/@n) then map { 'n': string($e/@n) } else (),
      if ($e/@kind) then map { 'kind': string($e/@kind) } else (),
      if ($e/table) then map { 'tables': array { $e/table ! local:block(.) } } else ()
    ))
};

let $patents := doc($corpus)/patents
return map {
  'patents': array {
    for $a in $patents/application
    return map {
      'id': string($a/@id),
      'title': string($a/title),
      'paragraph_count': xs:integer($a/@paragraphs),
      'claim_count': xs:integer($a/@claims),
      'abstract': string($a/abstract),
      'description': array {
        for $s in $a/description/*
        return if ($s/self::section)
          then map { 'section': string($s/@name), 'blocks': array { $s/* ! local:block(.) } }
          else local:block($s)
      },
      'claims': map {
        'independent': array { tokenize($a/claims/@independent) ! xs:integer(.) },
        'items': array {
          for $c in $a/claims/claim
          return map {
            'n': xs:integer($c/@n),
            'kind': string($c/@kind),
            'parents': array { tokenize($c/@parents) ! xs:integer(.) },
            'text': string($c)
          }
        }
      }
    }
  }
}
