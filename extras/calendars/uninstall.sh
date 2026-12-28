#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Unsubscribes Thunderbird from the calendars listed in calendars.conf (the file is kept).
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
. "$MODULE_DIR/calendars.sh"

[ -f "$CAL_CONF" ] || { echo "   No $CAL_CONF, nothing to remove."; exit 0; }
profile="$(tb_profile)" || { warn "No Thunderbird profile found."; exit 0; }
if ! wait_tb_closed; then
  warn "Thunderbird is open, so no calendar was removed. Remove them in the Calendar tab instead."
  exit 0
fi
prefs="$profile/prefs.js"
[ -f "$prefs" ] || exit 0

while IFS="$(printf '\t')" read -r name _ link; do
  ids="$(cal_ids_for "$link" "$prefs")"
  [ -n "$ids" ] || continue
  for id in $ids; do
    grep -vF "\"calendar.registry.$id." "$prefs" > "$prefs.kit-tmp" || true
    mv "$prefs.kit-tmp" "$prefs"
  done
  echo "   $name: unsubscribed"
done <<LIST
$(cal_entries)
LIST
echo "   Your list of calendars is kept in $CAL_CONF."
