# SPDX-License-Identifier: GPL-3.0-or-later
# Shared helpers for install.sh, uninstall.sh and module hooks. Source, don't run.
# Hooks get these variables: KIT_ROOT, KIT_DIST, KIT_OS (Darwin|Linux), MODULE_DIR, MODULE_NAME.

say()  { printf '\033[1m==> %s\033[0m\n' "$*"; }
warn() { printf '\033[33mWarning:\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[31mError:\033[0m %s\n' "$*" >&2; exit 1; }

# kit_python: print the absolute path of a Python 3.9+ whose SQLite supports
# FTS5 with contentless_delete (SQLite 3.43+). Honours $KIT_PYTHON.
kit_python() {
  local cmd="${KIT_PYTHON:-python3}" py
  command -v "$cmd" >/dev/null 2>&1 || die "python3 not found. Install Python 3.9 or newer, or pass --python."
  py="$("$cmd" -c 'import sys; print(sys.executable)')"
  "$py" - <<'EOF' || die "Python at $py is too old or its SQLite lacks FTS5 with contentless_delete (needs SQLite 3.43+). Install a recent Python (Homebrew or python.org) and pass --python."
import sys, sqlite3
assert sys.version_info >= (3, 9)
sqlite3.connect(":memory:").execute("CREATE VIRTUAL TABLE t USING fts5(a, content='', contentless_delete=1)")
EOF
  printf '%s\n' "$py"
}

# Reads extras/<name>/module.conf in a subshell-safe way: sets MOD_* variables.
load_module_conf() {
  local dir="$1"
  NAME="" TITLE="" DESCRIPTION="" PLATFORMS="Darwin Linux" REQUIRES="" ADDONS=""
  # shellcheck disable=SC1091
  . "$dir/module.conf"
  MOD_NAME="${NAME:-$(basename "$dir")}"
  MOD_TITLE="${TITLE:-$MOD_NAME}"
  MOD_DESCRIPTION="$DESCRIPTION"
  MOD_PLATFORMS="$PLATFORMS"
  MOD_REQUIRES="$REQUIRES"
  MOD_ADDONS="$ADDONS"
}

# module_addons DIR: print one line per Thunderbird add-on the module installs,
# as "id|source|name". source is a local .xpi path (the module's own add-on,
# packaged by build-xpi.sh) or "store:<slug>" for one from addons.thunderbird.net.
# Call load_module_conf first.
module_addons() {
  local dir="$1" slug id name
  if [ -f "$dir/addon/manifest.json" ]; then
    id="$(addon_id "$dir/addon/manifest.json")"
    printf '%s|%s|%s\n' "$id" "$(ls "$KIT_DIST/$(basename "$dir")"-*.xpi 2>/dev/null | head -1)" "$MOD_TITLE"
  fi
  printf '%s\n' "$MOD_ADDONS" | while read -r slug id name; do
    if [ -n "$slug" ]; then printf '%s|store:%s|%s\n' "$id" "$slug" "$name"; fi
  done
}

addon_id() { sed -n 's/.*"id": *"\([^"]*\)".*/\1/p' "$1" | head -1; }

# ---- Thunderbird profile ---------------------------------------------------

# tb_profile: print the profile folder Thunderbird opens by default (or $KIT_TB_PROFILE).
tb_profile() {
  if [ -n "${KIT_TB_PROFILE:-}" ]; then
    [ -d "$KIT_TB_PROFILE" ] && printf '%s\n' "$KIT_TB_PROFILE"
    return
  fi
  local base path
  if [ "$KIT_OS" = Darwin ]; then base="$HOME/Library/Thunderbird"; else base="$HOME/.thunderbird"; fi
  [ -f "$base/profiles.ini" ] || return 1
  # The [Install…] section names the profile this Thunderbird installation uses;
  # older setups only mark one [Profile…] with Default=1.
  path="$(tr -d '\r' < "$base/profiles.ini" | awk -v base="$base" '
    /^\[/ { sec = $0; next }
    { i = index($0, "="); if (!i) next; k = substr($0, 1, i - 1); v = substr($0, i + 1) }
    sec ~ /^\[Install/ && k == "Default" && inst == "" { inst = v }
    sec ~ /^\[Profile/ {
      if (!(sec in seen)) { seen[sec] = 1; n++; order[n] = sec; rel[sec] = 1 }
      if (k == "Path") p[sec] = v
      if (k == "IsRelative") rel[sec] = v
      if (k == "Default" && v == "1") def = sec
    }
    END {
      if (inst != "") { print (substr(inst, 1, 1) == "/" ? inst : base "/" inst); exit }
      s = (def != "" ? def : order[1]); if (s == "") exit
      print (rel[s] == "0" ? p[s] : base "/" p[s])
    }')"
  [ -n "$path" ] && [ -d "$path" ] && printf '%s\n' "$path"
}

tb_running() { pgrep -x thunderbird >/dev/null 2>&1 || pgrep -x thunderbird-bin >/dev/null 2>&1; }

# wait_tb_closed: return 0 once Thunderbird is closed, 1 if the user skips
# (or if it's running and nobody can be asked).
wait_tb_closed() {
  local ans
  while tb_running; do
    [ -t 0 ] || return 1
    read -r -p "   Quit Thunderbird, then press Enter (or type s to skip this step): " ans
    case "$ans" in [sS]*) return 1 ;; esac
  done
}

# fetch_store_addon SLUG ID: download the latest version of an add-on from
# addons.thunderbird.net into $KIT_DIST/store, check it is the expected add-on,
# and print the file's path.
fetch_store_addon() {
  local slug="$1" id="$2" out="$KIT_DIST/store/$2.xpi"
  mkdir -p "$KIT_DIST/store"
  curl -fsSL --max-time 120 -o "$out.part" \
    "https://addons.thunderbird.net/thunderbird/downloads/latest/$slug/latest.xpi" || { rm -f "$out.part"; return 1; }
  if ! unzip -p "$out.part" manifest.json 2>/dev/null | grep -q "\"$id\""; then
    rm -f "$out.part"; return 1
  fi
  mv "$out.part" "$out"
  printf '%s\n' "$out"
}

# tb_version PROFILE: print the Thunderbird version that last opened this profile (e.g. 162.0), if known.
tb_version() {
  [ ! -f "$1/compatibility.ini" ] || tr -d '\r' < "$1/compatibility.ini" | sed -n 's/^LastVersion=\([0-9][0-9.]*\).*/\1/p'
}

# addon_max_version XPI: print the newest Thunderbird version the file says it supports, if it sets one.
addon_max_version() {
  unzip -p "$1" manifest.json 2>/dev/null | tr -d '\r\n' |
    sed -n 's/.*"strict_max_version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p'
}

# version_over VERSION MAX: true if VERSION is newer than MAX. MAX can be like 160.0, 160.* or 160.0a1
# (a pre-release: 160.0 itself is newer). An empty VERSION or MAX is never over.
version_over() {
  [ -n "$1" ] && [ -n "$2" ] || return 1
  awk -v v="$1" -v m="$2" 'BEGIN {
    n = split(v, a, "."); k = split(m, b, "."); if (k > n) n = k
    for (i = 1; i <= n; i++) {
      if (b[i] == "*") exit 1
      if (a[i] + 0 != b[i] + 0) exit !(a[i] + 0 > b[i] + 0)
      if (b[i] ~ /[a-z]/) exit 0
    }
    exit 1
  }'
}

all_modules() {
  local d
  for d in "$KIT_ROOT"/extras/*/; do
    if [ -f "$d/module.conf" ]; then basename "$d"; fi
  done
}
