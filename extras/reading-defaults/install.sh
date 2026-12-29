#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Sets easier-to-read defaults (font size, density, sender names) in the Thunderbird profile.
# Each default is set once per profile and never replaces a value the user has chosen, except
# "oldest first": Thunderbird saves that one itself when it updates an old profile, so it can't
# be told apart from a choice. It is replaced once, with a message.
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/defaults.sh"

profile="$(tb_profile)" || { warn "No Thunderbird profile found. Start Thunderbird once, or pass --profile."; exit 0; }
prefs="$profile/prefs.js"
[ -f "$prefs" ] || { warn "No prefs.js in $profile. Start Thunderbird once first."; exit 0; }
has() { grep -qF "$1" "$prefs"; }
if has "\"$READING_MARK\"" && has "\"$NEWEST_MARK\""; then
  echo "   Reading defaults: already set once, left as they are"
  exit 0
fi
# Thunderbird rewrites prefs.js when it quits, so it has to be closed.
if ! wait_tb_closed; then
  warn "Thunderbird is open, so the reading defaults weren't set. Run ./install.sh --with reading-defaults again with it closed."
  exit 0
fi

drop() { grep -vF "$1" "$prefs" > "$prefs.malimbe-tmp" || true; mv "$prefs.malimbe-tmp" "$prefs"; }

# Newest first is Thunderbird's own default, so removing the saved value is enough.
if ! has "\"$NEWEST_MARK\""; then
  replaced=false
  if has "$OLDEST_FIRST"; then
    drop "$OLDEST_FIRST"
    replaced=true
    echo "   Replaced oldest first with newest first, for searches and new folders"
    echo "   (to go back: Settings > Appearance > Default sort order)"
  fi
  printf '\nuser_pref("%s", %s);\n' "$NEWEST_MARK" "$replaced" >> "$prefs"
fi
if has "\"$READING_MARK\""; then exit 0; fi

new=""
names_changed=0
while IFS='|' read -r pref value what; do
  if grep -qF "\"$pref\"" "$prefs"; then
    echo "   Kept your own setting instead of $what"
  else
    new="${new}user_pref(\"$pref\", $value);
"
    if [ "$pref" = mail.addressDisplayFormat ]; then names_changed=1; fi
    echo "   Set $what"
  fi
done <<EOF
$(reading_defaults)
EOF
if [ "$names_changed" = 1 ]; then
  # Thunderbird keeps the names it shows in each folder's index and only refreshes them
  # when this counter goes up, as it does when the setting is changed in its Settings.
  counter="mail.displayname.version"
  n="$(sed -n "s/^user_pref(\"$counter\", \([0-9]*\));.*/\1/p" "$prefs" | tail -1)"
  new="${new}user_pref(\"$counter\", $(( ${n:-0} + 1 )));
"
fi
printf '\n%suser_pref("%s", true);\n' "$new" "$READING_MARK" >> "$prefs"
