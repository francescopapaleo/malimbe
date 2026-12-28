#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Packages the add-ons into dist/ and prints their paths. Set NO_CHAT=1 to leave the chat out.
#   scripts/build.sh /path/to/module...   package these modules' add-ons instead
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
command -v zip >/dev/null 2>&1 || { echo "zip is required (e.g. apt install zip)" >&2; exit 1; }
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$ROOT/dist"

pack() { # NAME FOLDER
  local version out
  version="$(sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$2/manifest.json" | head -1)"
  out="$ROOT/dist/$1-$version.xpi"
  rm -f "$ROOT/dist/$1"-[0-9]*.xpi
  (cd "$2" && zip -q -r -X "$out" . -x '.*' '*/.*')
  echo "$out"
}

if [ $# -gt 0 ]; then
  for dir in "$@"; do pack "$(basename "$dir")" "$dir/addon"; done
  exit 0
fi

cp -R "$ROOT/addon" "$tmp/main"
cp "$ROOT/LICENSE" "$tmp/main/"
rm -f "$ROOT"/dist/malimbe-docking-*.xpi
if [ -d "$ROOT/chat" ] && [ -z "${NO_CHAT:-}" ]; then
  cp -R "$ROOT/chat/addon/." "$tmp/main/"
  cp -R "$ROOT/chat/dock" "$tmp/dock"
  cp "$ROOT/LICENSE" "$tmp/dock/"
  pack malimbe-docking "$tmp/dock"
fi
cp -R "$ROOT/theme" "$tmp/theme"
cp "$ROOT/LICENSE" "$tmp/theme/"
pack malimbe-theme "$tmp/theme"
pack malimbe "$tmp/main"
