# SPDX-License-Identifier: GPL-3.0-or-later
# Shared by the calendars module scripts. Source, don't run.
# The list of calendars lives outside the repo because feed links usually carry a secret key.
CAL_CONF="${KIT_CALENDARS:-${XDG_CONFIG_HOME:-$HOME/.config}/malimbe/calendars.conf}"

# cal_entries: print "name<TAB>color<TAB>link" for each calendar in $CAL_CONF.
cal_entries() {
  sed -e 's/\r$//' -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' "$CAL_CONF" |
    awk -F'|' 'NF >= 3 {
      for (i = 1; i <= NF; i++) gsub(/^[[:space:]]+|[[:space:]]+$/, "", $i)
      link = $NF; color = $(NF - 1); name = $1
      for (i = 2; i < NF - 1; i++) name = name " | " $i   # names may contain "|"
      print name "\t" color "\t" link
    }'
}

# cal_ids_for LINK PREFS: print the registry ids of calendars subscribed to LINK.
cal_ids_for() {
  grep -F "\", \"$1\");" "$2" | sed -n 's/.*"calendar\.registry\.\([^.]*\)\.uri".*/\1/p'
}

# pref_str: escape a value for a prefs.js string.
pref_str() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

new_uuid() {
  if command -v uuidgen >/dev/null 2>&1; then uuidgen | tr 'A-Z' 'a-z'
  else cat /proc/sys/kernel/random/uuid; fi
}
