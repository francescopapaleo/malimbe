#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Adds the stylesheet for Thunderbird Conversations to the profile (chrome/userContent.css).
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/common.sh"

profile="$(tb_profile)" || { warn "No Thunderbird profile found. Start Thunderbird once, or pass --profile."; exit 0; }
prefs="$profile/prefs.js"
[ -f "$prefs" ] || { warn "No prefs.js in $profile. Start Thunderbird once first."; exit 0; }
# Thunderbird rewrites prefs.js when it quits, so it has to be closed.
if ! wait_tb_closed; then
  warn "Thunderbird is open, so the style wasn't installed. Run ./install.sh --with conversations-style again with it closed."
  exit 0
fi

user="$profile/chrome/userContent.css"
mkdir -p "$profile/chrome"
# The style of Conversations, then the add-on's readable emails, which can't reach Conversations by itself.
{
  cat "$MODULE_DIR/style.css"
  printf '\n@-moz-document %s {\n' "$EMAILS"
  cat "$KIT_ROOT/addon/reading/mail.css"
  printf '}\n'
} > "$profile/chrome/$SHEET"
# @import only works at the top of a stylesheet. The user's own rules stay below it.
[ -f "$user" ] || : > "$user"
if ! grep -qF "$IMPORT" "$user"; then
  own="$(cat "$user"; printf x)"
  printf '%s\n%s' "$IMPORT" "${own%x}" > "$user"
fi
# Thunderbird ignores userContent.css unless this setting is on.
if ! grep -qF "user_pref(\"$STYLES_PREF\", true);" "$prefs"; then
  drop_lines "\"$STYLES_PREF\"" "$prefs"
  printf 'user_pref("%s", true);\nuser_pref("%s", true);\n' "$STYLES_PREF" "$MARK_PREF" >> "$prefs"
fi
echo "   Style installed. It applies the next time you start Thunderbird."
