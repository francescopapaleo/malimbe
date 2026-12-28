#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Checks the code, builds the add-ons and runs the tests. GitHub runs it on every push and before a release.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "Python"
find . -name '*.py' -not -path './dist/*' -print0 | xargs -0 python3 -c '
import sys
for path in sys.argv[1:]:
    with open(path, encoding="utf-8") as f:
        compile(f.read(), path, "exec")'
echo "JavaScript"
while IFS= read -r f; do
  if grep -qE '^(import|export) ' "$f"; then node --input-type=module --check < "$f"; else node --check "$f"; fi
done < <(find addon chat tests -name '*.js' 2>/dev/null)
echo "Shell"
for f in install.sh uninstall.sh scripts/*.sh extras/*/*.sh tests/thunderbird/*.sh; do bash -n "$f"; done
echo "JSON"
while IFS= read -r f; do
  python3 -m json.tool "$f" >/dev/null || { echo "Invalid JSON: $f" >&2; exit 1; }
done < <(find . -name '*.json' -not -path './dist/*')
echo "Tests"
for f in tests/test_*.py chat/tests/test_*.py; do if [ -f "$f" ]; then python3 -B "$f"; fi; done
node --test tests/addon/*.test.mjs
echo "Installer"; ./install.sh --list >/dev/null
if command -v claude >/dev/null 2>&1; then
  echo "Claude Code plugin"
  claude plugin validate --strict .
  claude plugin validate --strict plugin
else
  echo "Claude Code plugin: skipped (claude not found)"
fi
echo "Add-ons"; ./scripts/build.sh
echo "All checks passed."
