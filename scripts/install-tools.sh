#!/usr/bin/env bash
# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
#
# Download the Java tools Antecedent runs, at pinned versions, each checked against a SHA-256:
#   Saxon-HE 12.9        XSLT 3.0 and Schematron (via SchXslt2)
#   XML Calabash 3.1.4   XProc 3.0/3.1 pipelines (jars listed in scripts/xmlcalabash.lock)
#   BaseX 12.3           XQuery 3.1
# into ./.tools (or the directory given as the first argument, or $ANTECEDENT_TOOLS), with
# wrapper scripts in .tools/bin: saxon, xmlcalabash, basex. Java 25 or later must be on PATH
# (or set JAVA to the java executable).
#
#   scripts/install-tools.sh            # into ./.tools
#   scripts/install-tools.sh /opt/antecedent-tools
#
# Antecedent finds the wrappers in ./.tools/bin of the source checkout or the workspace, or
# through the SAXON, XMLCALABASH and BASEX environment variables, or on PATH.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
dest=${1:-${ANTECEDENT_TOOLS:-$here/../.tools}}
mkdir -p "$dest/bin" "$dest/downloads"
dest=$(cd "$dest" && pwd)

SAXON_URL=https://github.com/Saxonica/Saxon-HE/releases/download/SaxonHE12-9/SaxonHE12-9J.zip
SAXON_SHA256=f2895bef3794112c650a158be27c39a86e88c1717ebb8e0e88067d1f07635d12
BASEX_URL=https://files.basex.org/releases/12.3/BaseX123.zip
BASEX_SHA256=e412cabfa94d93b91e1ceff999c235f837426e025ae7f1ad9ef604cfb2ed4050
MAVEN=https://repo1.maven.org/maven2

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

# fetch URL FILE SHA256: download unless already there with the right hash; fail on a mismatch.
fetch() {
  local url=$1 file=$2 want=$3
  if [ -f "$file" ] && [ "$(sha256 "$file")" = "$want" ]; then return 0; fi
  mkdir -p "$(dirname "$file")"
  curl --fail --silent --show-error --location --retry 3 -o "$file.part" "$url"
  local got
  got=$(sha256 "$file.part")
  if [ "$got" != "$want" ]; then
    rm -f "$file.part"
    echo "SHA-256 mismatch for $url: expected $want, got $got" >&2
    exit 1
  fi
  mv "$file.part" "$file"
}

java=${JAVA:-java}
if ! command -v "$java" >/dev/null 2>&1; then
  echo "java not found: install Java 25 (for example Temurin 25) or set JAVA" >&2
  exit 1
fi
major=$("$java" -XshowSettings:properties -version 2>&1 | sed -n 's/^ *java.specification.version = //p')
if [ -n "$major" ] && [ "${major%%.*}" -lt 25 ] 2>/dev/null; then
  echo "warning: Java $major found; Antecedent is tested with Java 25" >&2
fi

# Saxon-HE
if [ ! -f "$dest/saxon/.installed-12.9" ]; then
  echo "Saxon-HE 12.9"
  fetch "$SAXON_URL" "$dest/downloads/SaxonHE12-9J.zip" "$SAXON_SHA256"
  rm -rf "$dest/saxon" && mkdir -p "$dest/saxon"
  unzip -q "$dest/downloads/SaxonHE12-9J.zip" -d "$dest/saxon"
  touch "$dest/saxon/.installed-12.9"
fi

# BaseX
if [ ! -f "$dest/basex/.installed-12.3" ]; then
  echo "BaseX 12.3"
  fetch "$BASEX_URL" "$dest/downloads/BaseX123.zip" "$BASEX_SHA256"
  rm -rf "$dest/basex"
  unzip -q "$dest/downloads/BaseX123.zip" -d "$dest"
  touch "$dest/basex/.installed-12.3"
fi

# XML Calabash: every jar from the lock file
if [ ! -f "$dest/xmlcalabash/.installed-3.1.4" ]; then
  echo "XML Calabash 3.1.4"
  mkdir -p "$dest/xmlcalabash/lib"
  while read -r hash path; do
    case "$hash" in ''|'#'*) continue ;; esac
    fetch "$MAVEN/$path" "$dest/xmlcalabash/lib/$(basename "$path")" "$hash"
  done < "$here/xmlcalabash.lock"
  touch "$dest/xmlcalabash/.installed-3.1.4"
fi

# Wrappers. JAVA and JAVA_OPTS are read when they run.
cat > "$dest/bin/saxon" <<EOF
#!/bin/sh
exec "\${JAVA:-java}" \${JAVA_OPTS:-} -cp "$dest/saxon/saxon-he-12.9.jar:$dest/saxon/lib/*" net.sf.saxon.Transform "\$@"
EOF
cat > "$dest/bin/xmlcalabash" <<EOF
#!/bin/sh
exec "\${JAVA:-java}" \${JAVA_OPTS:-} -cp "$dest/xmlcalabash/lib/*" com.xmlcalabash.app.Main "\$@"
EOF
cat > "$dest/bin/basex" <<EOF
#!/bin/sh
exec "\${JAVA:-java}" \${JAVA_OPTS:-} \${BASEX_JVM:-} -cp "$dest/basex/BaseX.jar:$dest/basex/lib/custom/*:$dest/basex/lib/*" org.basex.BaseX "\$@"
EOF
chmod +x "$dest/bin/saxon" "$dest/bin/xmlcalabash" "$dest/bin/basex"

"$dest/bin/saxon" '-?' 2>&1 | head -n 1 || true
echo "BaseX: $("$dest/bin/basex" "'works'")"
"$dest/bin/xmlcalabash" version 2>&1 | head -n 1 || true
echo "tools installed in $dest (wrappers in $dest/bin)"
