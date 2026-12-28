# SPDX-License-Identifier: GPL-3.0-or-later
# Where the local helper and its native-messaging manifests live. Source, don't run.
if [ "$KIT_OS" = Darwin ]; then
  HELPER_DIR="$HOME/Library/Application Support/malimbe"
  CACHE_DIR="$HOME/Library/Caches/malimbe"
  NM_DIRS=("$HOME/Library/Mozilla/NativeMessagingHosts"
           "$HOME/Library/Application Support/Mozilla/NativeMessagingHosts"
           "$HOME/Library/Application Support/Thunderbird/NativeMessagingHosts")
else
  HELPER_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/malimbe"
  CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/malimbe"
  NM_DIRS=("$HOME/.thunderbird/native-messaging-hosts" "$HOME/.mozilla/native-messaging-hosts")
fi

# write_host NAME PROGRAM: let the main add-on, and only it, start a program of the helper folder.
write_host() {
  local d
  for d in "${NM_DIRS[@]}"; do
    mkdir -p "$d"
    cat > "$d/$1.json" <<EOF
{
  "name": "$1",
  "description": "Malimbe local helper",
  "path": "$HELPER_DIR/$2",
  "type": "stdio",
  "allowed_extensions": ["main@malimbe"]
}
EOF
  done
}
