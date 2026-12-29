// SPDX-License-Identifier: GPL-3.0-or-later
// The add-on's settings, with their defaults.
const DEFAULTS = {
  mentions: true, // @mentions in new messages
  field: "cc", // where a mentioned person is added
  moveMenu: true, // "Move Conversation To" in the message list
  reading: true, // one font and size for received emails
};

export function getSettings() {
  return messenger.storage.local.get(DEFAULTS);
}
