#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
. "$KIT_ROOT/scripts/lib.sh"

if [ "$KIT_OS" = Darwin ]; then
  if command -v brew >/dev/null 2>&1; then
    brew services stop languagetool || true
    brew uninstall languagetool || true
  fi
else
  systemctl --user disable --now languagetool.service 2>/dev/null || true
  rm -f "${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/languagetool.service"
  systemctl --user daemon-reload 2>/dev/null || true
  rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/languagetool"
fi
echo "   LanguageTool server removed."
