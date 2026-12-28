#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Installs and starts a local LanguageTool server that starts at login.
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"
PORT=8081

if [ "$KIT_OS" = Darwin ]; then
  command -v brew >/dev/null 2>&1 || die "Homebrew is required for LanguageTool on macOS: https://brew.sh"
  brew list languagetool >/dev/null 2>&1 || brew install languagetool
  brew services start languagetool
else
  command -v java >/dev/null 2>&1 || die "Java 17+ is required (e.g. apt install openjdk-17-jre-headless)."
  command -v unzip >/dev/null 2>&1 || die "unzip is required."
  LT_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/languagetool"
  if ! ls "$LT_HOME"/LanguageTool-*/languagetool-server.jar >/dev/null 2>&1; then
    mkdir -p "$LT_HOME"
    tmp="$(mktemp -d)"
    curl -fL --progress-bar -o "$tmp/lt.zip" https://languagetool.org/download/LanguageTool-stable.zip
    unzip -q "$tmp/lt.zip" -d "$LT_HOME"
    rm -rf "$tmp"
  fi
  JAR="$(ls -d "$LT_HOME"/LanguageTool-*/languagetool-server.jar | sort -V | tail -1)"
  UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
  mkdir -p "$UNIT_DIR"
  cat > "$UNIT_DIR/languagetool.service" <<EOF
[Unit]
Description=LanguageTool server (local)

[Service]
ExecStart=$(command -v java) -cp "$JAR" org.languagetool.server.HTTPServer --port $PORT --allow-origin
Restart=on-failure

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now languagetool.service
fi

for _ in $(seq 1 45); do
  if curl -s -o /dev/null --max-time 2 "http://localhost:$PORT/v2/languages"; then
    echo "   LanguageTool is running on http://localhost:$PORT"
    break
  fi
  sleep 2
done
cat <<EOF
   Once the LanguageTool add-on is enabled in Thunderbird, open its settings and choose the
   local server http://localhost:$PORT/v2 under the advanced settings. In a new message,
   tick all your languages in the spelling menu: Thunderbird checks them all at once.
EOF
