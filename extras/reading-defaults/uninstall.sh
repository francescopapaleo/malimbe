#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Removes the reading defaults set by install.sh, except those changed since.
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/defaults.sh"

profile="$(tb_profile)" || exit 0
prefs="$profile/prefs.js"
[ -f "$prefs" ] && grep -qF -e "\"$READING_MARK\"" -e "\"$NEWEST_MARK\"" "$prefs" || exit 0
if ! wait_tb_closed; then
  warn "Thunderbird is open, so the reading defaults weren't removed."
  exit 0
fi
drop() { grep -vF "$1" "$prefs" > "$prefs.malimbe-tmp" || true; mv "$prefs.malimbe-tmp" "$prefs"; }
while IFS='|' read -r pref value _; do
  drop "user_pref(\"$pref\", $value);"
done <<EOF
$(reading_defaults)
EOF
drop "\"$READING_MARK\""
# Put back "oldest first" if install.sh replaced it.
if grep -qF "\"$NEWEST_MARK\", true" "$prefs" && ! grep -qF '"mailnews.default_sort_order"' "$prefs"; then
  printf '%s\n' "$OLDEST_FIRST" >> "$prefs"
fi
drop "\"$NEWEST_MARK\""
echo "   Reading defaults: removed"
