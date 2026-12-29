# SPDX-License-Identifier: GPL-3.0-or-later
# The settings of this extra. Source, don't run. One "pref|value|description" per line.
READING_MARK="extensions.malimbe.reading-defaults"

# Newest messages first has its own mark: true if "oldest first" was replaced, false if not needed.
NEWEST_MARK="extensions.malimbe.newest-first"
OLDEST_FIRST='user_pref("mailnews.default_sort_order", 1);'

reading_defaults() {
  # Thunderbird follows the system's font size: 11 on macOS, usually larger on Linux.
  if [ "$KIT_OS" = Darwin ]; then echo "mail.uifontsize|13|font size 13"; fi
  echo "mail.uidensity|2|relaxed density"
  echo "mail.addressDisplayFormat|2|names without email addresses in the message list"
}
