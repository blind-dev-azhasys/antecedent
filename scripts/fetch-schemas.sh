#!/usr/bin/env bash
# Copyright 2026 The Antecedent Authors
# SPDX-License-Identifier: Apache-2.0
#
# Download WIPO's XML schemas for ST.96 version 10.0 (Annex III), flattened edition, into
# ./.schemas/st96 (or <dir>/st96 for the directory given as the first argument, or
# $ANTECEDENT_SCHEMAS/st96), checked against a pinned SHA-256. The flattened edition is the
# one xmllint can validate against (one file per document type, no deep includes).
#
#   scripts/fetch-schemas.sh
#
# WIPO publishes the schemas at
#   https://www.wipo.int/standards/en/st96/v10-0/annex-iii/index.html
# They are not part of this repository.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
dest=${1:-${ANTECEDENT_SCHEMAS:-$here/../.schemas}}
mkdir -p "$dest"
dest=$(cd "$dest" && pwd)

URL=https://www.wipo.int/standards/en/st96/v10-0/annex-iii/ST96XMLSchema_v10-0_Flattened.zip
SHA256=42cb7183e23c84c17a706b725528028234b84efcd83efa8dfdfcaf74edeacf3c
zip="$dest/ST96XMLSchema_v10-0_Flattened.zip"

sha256() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

if [ -f "$dest/st96/.installed-V10_0" ] && [ -f "$dest/st96/ApplicationBody_V10_0.xsd" ]; then
  echo "ST.96 V10_0 schemas already in $dest/st96"
  exit 0
fi

if ! [ -f "$zip" ] || [ "$(sha256 "$zip")" != "$SHA256" ]; then
  curl --fail --silent --show-error --location --retry 3 -A "antecedent-fetch-schemas" -o "$zip.part" "$URL"
  got=$(sha256 "$zip.part")
  if [ "$got" != "$SHA256" ]; then
    rm -f "$zip.part"
    echo "SHA-256 mismatch for $URL: expected $SHA256, got $got" >&2
    echo "WIPO may have republished the file; check it and update SHA256 in $0" >&2
    exit 1
  fi
  mv "$zip.part" "$zip"
fi

rm -rf "$dest/st96"
mkdir -p "$dest/st96"
unzip -q "$zip" -d "$dest/st96"
for f in ApplicationBody_V10_0.xsd BibliographicData_V10_0.xsd SearchReport_V10_0.xsd; do
  [ -f "$dest/st96/$f" ] || { echo "$f missing from the archive" >&2; exit 1; }
done
touch "$dest/st96/.installed-V10_0"
echo "ST.96 V10_0 schemas (flattened) in $dest/st96"
