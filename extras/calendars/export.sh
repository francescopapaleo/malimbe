#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Writes the read-only network calendars (.ics links) of your Thunderbird profile to the
# private calendars.conf, so ./install.sh --with calendars can set them up on another computer.
# Links are never printed. Share the file only privately.
#   extras/calendars/export.sh [--profile /path/to/profile]
set -euo pipefail
KIT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KIT_OS="$(uname -s)"
export KIT_ROOT KIT_OS
. "$KIT_ROOT/scripts/lib.sh"
. "$KIT_ROOT/extras/calendars/calendars.sh"
[ "${1:-}" != --profile ] || export KIT_TB_PROFILE="$2"

profile="$(tb_profile)" || die "No Thunderbird profile found (pass --profile)."
prefs="$profile/prefs.js"
[ -f "$prefs" ] || die "No prefs.js in $profile."

get() { sed -n "s/^user_pref(\"calendar\.registry\.$1\.$2\", \"\(.*\)\");$/\1/p" "$prefs" | head -1 | sed -e 's/\\"/"/g' -e 's/\\\\/\\/g'; }

mkdir -p "$(dirname "$CAL_CONF")"
[ -f "$CAL_CONF" ] || ( umask 077; printf '# Calendars Thunderbird subscribes to (read-only), one per line:\n#   name | color | link\n# Keep this file private: feed links usually contain a secret key.\n' > "$CAL_CONF" )
chmod 600 "$CAL_CONF"

n=0
for id in $(sed -n 's/^user_pref("calendar\.registry\.\([^.]*\)\.type", "ics");$/\1/p' "$prefs"); do
  link="$(get "$id" uri)"
  case "$link" in http*) ;; *) continue ;; esac
  name="$(get "$id" name)"
  if grep -qF "| $link" "$CAL_CONF"; then echo "   $name: already listed"; continue; fi
  printf '%s | %s | %s\n' "$name" "$(get "$id" color)" "$link" >> "$CAL_CONF"
  echo "   $name: added"
  n=$((n + 1))
done
echo "$n calendar(s) added to $CAL_CONF"
