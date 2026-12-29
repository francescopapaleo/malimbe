#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Removes Malimbe from this computer.
#
#   ./uninstall.sh                  remove Malimbe, and keep the extras
#   ./uninstall.sh --extras NAME... remove only these extras
#
#   ./uninstall.sh --module /path    remove only this module, kept outside this folder
#
# Options: --profile /path/to/profile   Thunderbird profile (default: the one Thunderbird opens)
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "$0")" && pwd)"
KIT_DIST="$KIT_ROOT/dist"
KIT_OS="$(uname -s)"
export KIT_ROOT KIT_DIST KIT_OS
. "$KIT_ROOT/scripts/lib.sh"

EXTRA_DIRS=() ONLY_EXTRAS=0
while [ $# -gt 0 ]; do
  case "$1" in
    --extras) ONLY_EXTRAS=1 ;;
    --module) [ -f "${2:-}/module.conf" ] || die "No module.conf in: ${2:-}"
              ONLY_EXTRAS=1; EXTRA_DIRS+=("$(cd "$2" && pwd)"); shift ;;
    --profile) [ -d "${2:-}" ] || die "No such profile folder: ${2:-}"
               export KIT_TB_PROFILE="$(cd "$2" && pwd)"; shift ;;
    -h|--help) sed -n '3,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) die "Unknown option: $1" ;;
    *) [ "$ONLY_EXTRAS" = 1 ] || die "Use --extras before the name of an extra."
       [ -f "$KIT_ROOT/extras/$1/module.conf" ] || die "Unknown extra: $1"
       EXTRA_DIRS+=("$KIT_ROOT/extras/$1") ;;
  esac
  shift
done
[ "$ONLY_EXTRAS" = 0 ] || [ ${#EXTRA_DIRS[@]} -gt 0 ] || die "Name the extras to remove (see ./install.sh --list)."

# Thunderbird drops an add-on whose file is gone from the profile at its next start.
EXT=""
if ! profile="$(tb_profile)"; then warn "No Thunderbird profile found, so its add-ons weren't removed."
elif wait_tb_closed; then EXT="$profile/extensions"
else warn "Thunderbird is open, so its add-ons weren't removed."; fi

remove_addon() { # ID NAME
  local id="$1" name="$2"
  if [ -z "$EXT" ]; then
    echo "   Remove $name in Thunderbird: Tools → Add-ons and Themes."
  elif [ -e "$EXT/$id.xpi" ]; then
    rm -f "${EXT:?}/${id:?}.xpi"
    echo "   $name: removed from Thunderbird"
  fi
}

if [ "$ONLY_EXTRAS" = 0 ]; then
  say "Removing Malimbe"
  remove_addon main@malimbe Malimbe
  remove_addon theme@malimbe "Malimbe Theme"
fi
for MODULE_DIR in ${EXTRA_DIRS[@]+"${EXTRA_DIRS[@]}"}; do
  MODULE_NAME="$(basename "$MODULE_DIR")"
  export MODULE_DIR MODULE_NAME
  load_module_conf "$MODULE_DIR"
  say "Removing $MOD_TITLE"
  if [ -f "$MODULE_DIR/uninstall.sh" ]; then bash "$MODULE_DIR/uninstall.sh"; fi
  while IFS='|' read -r id _ name; do
    if [ -n "$id" ]; then remove_addon "$id" "$name"; fi
  done <<EOF
$(module_addons "$MODULE_DIR")
EOF
done
