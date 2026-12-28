#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Removes the stylesheet for Thunderbird Conversations. The user's own userContent.css rules are kept.
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/common.sh"

profile="$(tb_profile)" || exit 0
user="$profile/chrome/userContent.css"
prefs="$profile/prefs.js"
[ -f "$profile/chrome/$SHEET" ] || exit 0
if ! wait_tb_closed; then
  warn "Thunderbird is open, so the style wasn't removed."
  exit 0
fi
rm -f "${profile:?}/chrome/$SHEET"
if [ -f "$user" ]; then
  drop_lines "$IMPORT" "$user"
  [ -s "$user" ] || rm -f "$user"
fi
# Turn custom stylesheets off again only if Malimbe turned them on and no others are left.
if [ -f "$prefs" ] && grep -qF "\"$MARK_PREF\"" "$prefs"; then
  if [ ! -f "$user" ] && [ ! -f "$profile/chrome/userChrome.css" ]; then drop_lines "\"$STYLES_PREF\"" "$prefs"; fi
  drop_lines "\"$MARK_PREF\"" "$prefs"
fi
echo "   Style for Thunderbird Conversations: removed"
