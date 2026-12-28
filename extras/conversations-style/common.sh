# SPDX-License-Identifier: GPL-3.0-or-later
# Shared by install.sh and uninstall.sh. Source, don't run.
SHEET="malimbe-conversations.css"
# Where received emails come from. They have the same addresses in Conversations and in Thunderbird's own view, so the
# readable style can't be limited to Conversations.
EMAILS='url-prefix("imap://"), url-prefix("mailbox://"), url-prefix("ews://"), url-prefix("x-moz-ews://"), url-prefix("graph://"), url-prefix("x-moz-graph://")'
IMPORT="@import url(\"$SHEET\");"
STYLES_PREF="toolkit.legacyUserProfileCustomizations.stylesheets"
# In prefs.js, says that Malimbe turned the setting on, so that uninstalling can turn it off again.
MARK_PREF="extensions.malimbe.stylesheets-turned-on"

# drop_lines TEXT FILE: remove the lines of FILE that contain TEXT. Writes through links and keeps permissions.
drop_lines() {
  local rest
  rest="$(grep -vF "$1" "$2"; printf x)"
  printf '%s' "${rest%x}" > "$2"
}
