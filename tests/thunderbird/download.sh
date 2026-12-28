#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Downloads Thunderbird for Linux from Mozilla and checks it, for the tests on GitHub.
#   tests/thunderbird/download.sh VERSION FOLDER     VERSION is like 153.0esr, or "latest"
set -euo pipefail
version="$1" folder="$2"
get() { curl -fsSL --retry 3 --max-time 300 "$@"; }
if [ "$version" = latest ]; then
  version="$(get https://product-details.mozilla.org/1.0/thunderbird_versions.json |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["LATEST_THUNDERBIRD_VERSION"])')"
fi
base="https://archive.mozilla.org/pub/thunderbird/releases/$version"
file="linux-x86_64/en-US/thunderbird-$version.tar.xz"
mkdir -p "$folder"
get -o "$folder/thunderbird.tar.xz" "$base/$file"
sum="$(get "$base/SHA256SUMS" | awk -v file="$file" '$2 == file { print $1 }')"
[ -n "$sum" ] || { echo "No checksum for $file" >&2; exit 1; }
echo "$sum  $folder/thunderbird.tar.xz" | sha256sum -c -
tar -xJf "$folder/thunderbird.tar.xz" -C "$folder"
