#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Malimbe installer (macOS and Linux). Run it again to update.
#
#   ./install.sh                    install Malimbe: the add-on, its theme and the local helper
#   ./install.sh --with EXTRA...    also install these extras (e.g. --with send-later languagetool)
#   ./install.sh --no-assistant     only the add-on and theme: no helper, nothing that works with Claude Code
#   ./install.sh --list             list the extras
#
# Options: --docking                    also install the docking add-on, if this copy includes the chat
#          --module /path/to/module   also install a module kept outside this folder (see CONTRIBUTING.md)
#          --no-plugin-steps          don't explain how to add the Claude Code plugin
#          --python /path/to/python3    Python used by the helper
#          --profile /path/to/profile   Thunderbird profile (default: the one Thunderbird opens)
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "$0")" && pwd)"
KIT_DIST="$KIT_ROOT/dist"
KIT_OS="$(uname -s)"
export KIT_ROOT KIT_DIST KIT_OS
. "$KIT_ROOT/scripts/lib.sh"
. "$KIT_ROOT/scripts/paths.sh"

case "$KIT_OS" in Darwin|Linux) ;; *) die "Unsupported system: $KIT_OS (macOS and Linux only)." ;; esac

EXTRA_DIRS=() ASSISTANT=1 DOCKING=0 PLUGIN_STEPS=1
while [ $# -gt 0 ]; do
  case "$1" in
    --with) [ $# -gt 1 ] || die "Name the extras after --with (see --list)." ;;
    --no-assistant) ASSISTANT=0 ;;
    --docking) DOCKING=1 ;;
    --no-plugin-steps) PLUGIN_STEPS=0 ;;
    --module) [ -f "${2:-}/module.conf" ] || die "No module.conf in: ${2:-}"
              EXTRA_DIRS+=("$(cd "$2" && pwd)"); shift ;;
    --list)
      echo "Extras (see THIRD-PARTY-NOTICES.md for who makes them and their licences):"
      for m in $(all_modules); do
        load_module_conf "$KIT_ROOT/extras/$m"
        printf '  %-15s %s\n' "$m" "$MOD_TITLE"
        printf '%s\n' "$MOD_DESCRIPTION" | fold -s -w 80 | sed 's/^/                  /'
      done
      exit 0 ;;
    --python) export KIT_PYTHON="${2:-}"; shift ;;
    --profile) [ -d "${2:-}" ] || die "No such profile folder: ${2:-}"
               export KIT_TB_PROFILE="$(cd "$2" && pwd)"; shift ;;
    -h|--help) sed -n '3,14p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) die "Unknown option: $1 (see --help)" ;;
    *) [ -f "$KIT_ROOT/extras/$1/module.conf" ] || die "Unknown extra: $1 (see --list)"
       EXTRA_DIRS+=("$KIT_ROOT/extras/$1") ;;
  esac
  shift
done

# ---- Malimbe itself
ADDON_LIST=""   # one "id|source|name" line per Thunderbird add-on to install
say "Malimbe"
built="$("$KIT_ROOT/scripts/build.sh")"
ADDON_LIST="main@malimbe|$(printf '%s\n' "$built" | grep '/malimbe-[0-9]')|Malimbe
theme@malimbe|$(printf '%s\n' "$built" | grep '/malimbe-theme-')|Malimbe Theme
"
if [ "$DOCKING" = 1 ]; then
  dock="$(printf '%s\n' "$built" | grep '/malimbe-docking-' || true)"
  [ -n "$dock" ] || die "This copy of Malimbe doesn't include the chat, so there is nothing to dock."
  ADDON_LIST="${ADDON_LIST}dock@malimbe|$dock|Malimbe Docking
"
fi

if [ "$ASSISTANT" = 1 ] && PY="$(kit_python)"; then
  mkdir -p "$HELPER_DIR"
  { echo "#!$PY"; tail -n +2 "$KIT_ROOT/helper/bridge.py"; } > "$HELPER_DIR/bridge.py"
  chmod 755 "$HELPER_DIR/bridge.py"
  write_host malimbe_bridge bridge.py
  if [ -f "$KIT_ROOT/chat/install.sh" ]; then . "$KIT_ROOT/chat/install.sh"; fi
  echo "   Local helper installed in $HELPER_DIR"
  if [ "$KIT_OS" = Linux ]; then
    if { command -v snap >/dev/null 2>&1 && snap list thunderbird >/dev/null 2>&1; } ||
       { command -v flatpak >/dev/null 2>&1 && flatpak info org.mozilla.Thunderbird >/dev/null 2>&1; }; then
      warn "Thunderbird is a Snap or Flatpak here, which can block the helper. Use the distribution package or the thunderbird.net tarball."
    fi
  fi
elif [ "$ASSISTANT" = 1 ]; then
  ASSISTANT=0
  warn "The assistant was left out. The rest of Malimbe works without it."
fi

# ---- extras
for MODULE_DIR in ${EXTRA_DIRS[@]+"${EXTRA_DIRS[@]}"}; do
  MODULE_NAME="$(basename "$MODULE_DIR")"
  export MODULE_DIR MODULE_NAME
  load_module_conf "$MODULE_DIR"
  say "$MOD_TITLE"
  if [ -d "$MODULE_DIR/addon" ]; then "$KIT_ROOT/scripts/build.sh" "$MODULE_DIR" >/dev/null; fi
  ADDON_LIST="$ADDON_LIST$(module_addons "$MODULE_DIR")
"
  if [ -f "$MODULE_DIR/install.sh" ]; then bash "$MODULE_DIR/install.sh"; fi
done

# ---- Thunderbird add-ons
# Add-ons copied into the profile's extensions/ folder while Thunderbird is closed
# are picked up at its next start. Thunderbird keeps new ones disabled until the
# user enables them; updated ones keep their state and settings.
MANUAL=""
NEW_ADDONS=""
TOO_OLD=""      # new add-ons whose file sets a limit below this Thunderbird's version
manual_step() { MANUAL="$MANUAL$1
"; }

install_addons() {
  local profile ext id src name xpi version
  [ -n "$(printf '%s' "$ADDON_LIST" | tr -d '[:space:]')" ] || return 0
  say "Thunderbird add-ons"
  if ! profile="$(tb_profile)"; then
    warn "No Thunderbird profile found. Start Thunderbird once, or pass --profile."
  else
    echo "   Profile: $profile"
    if ! wait_tb_closed; then
      warn "Thunderbird is open, so its add-ons weren't installed."
      profile=""
    fi
  fi
  version="${profile:+$(tb_version "$profile")}"
  ext="${profile:+$profile/extensions}"
  [ -z "$ext" ] || mkdir -p "$ext"

  while IFS='|' read -r id src name; do
    [ -n "$id" ] || continue
    case "$src" in
      store:*)
        if [ -z "$ext" ]; then
          manual_step "Search for \"$name\" and click Add to Thunderbird (https://addons.thunderbird.net/thunderbird/addon/${src#store:}/)"
        elif [ -e "$ext/$id.xpi" ] || [ -e "$ext/$id" ]; then
          echo "   $name: already installed (Thunderbird keeps it up to date)"
        elif xpi="$(fetch_store_addon "${src#store:}" "$id")"; then
          cp "$xpi" "$ext/$id.xpi"
          echo "   $name: installed"
          NEW_ADDONS="$NEW_ADDONS, $name"
          if version_over "$version" "$(addon_max_version "$xpi")"; then TOO_OLD="$TOO_OLD, $name"; fi
        else
          warn "Couldn't download $name from addons.thunderbird.net."
          manual_step "Search for \"$name\" and click Add to Thunderbird (https://addons.thunderbird.net/thunderbird/addon/${src#store:}/)"
        fi ;;
      *)
        if [ -z "$ext" ]; then
          manual_step "⚙ → Install Add-on From File… and choose $src"
        elif [ -e "$ext/$id.xpi" ]; then
          if cmp -s "$src" "$ext/$id.xpi"; then echo "   $name: up to date"
          else cp "$src" "$ext/$id.xpi"; echo "   $name: updated"; fi
        else
          cp "$src" "$ext/$id.xpi"
          echo "   $name: installed"
          NEW_ADDONS="$NEW_ADDONS, $name"
        fi ;;
    esac
  done <<EOF
$ADDON_LIST
EOF
}
install_addons

echo
say "Done"
if [ -n "$NEW_ADDONS" ]; then
  printf '\n\033[1;33mOne more step: enable the new add-ons.\033[0m\n'
  cat <<EOF
Start Thunderbird. It asks you to confirm each add-on it finds for the first time
(${NEW_ADDONS#, }). If you miss the prompt, turn them on in Tools → Add-ons and Themes.
EOF
  case "$NEW_ADDONS" in *"Malimbe Theme"*) echo "To use the Malimbe theme, enable it there under Themes." ;; esac
fi
# The add-ons site can raise an add-on's limit without a new file; Thunderbird learns it when it checks for updates.
if [ -n "$TOO_OLD" ]; then
  printf '\n\033[1;33mThunderbird may say these are incompatible: %s.\033[0m\n' "${TOO_OLD#, }"
  cat <<EOF
Their files were made for an older Thunderbird, but they may support yours by now. In Tools → Add-ons and Themes
→ Extensions, click ⚙ → Check for Updates, then turn them on. If the warning stays after a restart, they don't
support your version yet.
EOF
fi
if [ -n "$MANUAL" ]; then
  printf '\n\033[1;33mOne more step: install these add-ons in Thunderbird yourself.\033[0m\n'
  echo "In Thunderbird: Tools → Add-ons and Themes, then for each one:"
  printf '%s' "$MANUAL" | sed 's/^/  - /'
  echo "Or run ./install.sh again with Thunderbird closed."
fi
if [ "$ASSISTANT" = 1 ] && [ "$PLUGIN_STEPS" = 1 ]; then
  cat <<EOF

To work with Claude Code:
  1. In Claude Code, add the plugin:
       /plugin marketplace add $KIT_ROOT
       /plugin install malimbe@malimbe
  2. In Thunderbird, open the Malimbe settings and turn on the assistant.
EOF
fi
