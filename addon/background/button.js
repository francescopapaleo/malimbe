// SPDX-License-Identifier: GPL-3.0-or-later
// The toolbar button opens the settings.
export function onButton() {
  return messenger.runtime.openOptionsPage();
}
