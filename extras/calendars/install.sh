#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Subscribes Thunderbird to the calendars listed in the private calendars.conf.
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/calendars.sh"

if [ ! -f "$CAL_CONF" ]; then
  mkdir -p "$(dirname "$CAL_CONF")"
  ( umask 077; cat > "$CAL_CONF" <<'CONF'
# Calendars Thunderbird subscribes to (read-only), one per line:
#   name | color | link
# Keep this file private: feed links usually contain a secret key.
# Example:
#   Team | Absences | #ff9800 | https://calendar.example.com/feed.ics?key=...
CONF
  )
  echo "   Created $CAL_CONF"
  echo "   Add your calendar links to it (or run extras/calendars/export.sh), then run ./install.sh --with calendars again."
  exit 0
fi
chmod 600 "$CAL_CONF"

entries="$(cal_entries)"
if [ -z "$entries" ]; then
  echo "   No calendars listed in $CAL_CONF yet."
  exit 0
fi

profile="$(tb_profile)" || { warn "No Thunderbird profile found. Start Thunderbird once, or pass --profile."; exit 0; }
if ! wait_tb_closed; then
  warn "Thunderbird is open, so no calendar was added. Run ./install.sh --with calendars again with it closed."
  exit 0
fi
prefs="$profile/prefs.js"
[ -f "$prefs" ] || { warn "No prefs.js in $profile. Start Thunderbird once first."; exit 0; }

added=0
while IFS="$(printf '\t')" read -r name color link; do
  if [ -n "$(cal_ids_for "$link" "$prefs")" ]; then
    echo "   $name: already subscribed"
    continue
  fi
  id="$(new_uuid)"
  k="calendar.registry.$id"
  {
    printf 'user_pref("%s.type", "ics");\n' "$k"
    printf 'user_pref("%s.uri", "%s");\n' "$k" "$(pref_str "$link")"
    printf 'user_pref("%s.name", "%s");\n' "$k" "$(pref_str "$name")"
    printf 'user_pref("%s.color", "%s");\n' "$k" "$(pref_str "${color:-#9e9e9e}")"
    printf 'user_pref("%s.readOnly", true);\n' "$k"
    printf 'user_pref("%s.refreshInterval", "15");\n' "$k"
    printf 'user_pref("%s.cache.enabled", true);\n' "$k"
    printf 'user_pref("%s.calendar-main-in-composite", true);\n' "$k"
  } >> "$prefs"
  echo "   $name: subscribed"
  added=$((added + 1))
done <<LIST
$entries
LIST
[ "$added" = 0 ] || echo "   Start Thunderbird: the calendars appear in the Calendar tab and refresh every 15 minutes."
