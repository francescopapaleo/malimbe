// SPDX-License-Identifier: GPL-3.0-or-later
// The add-on's settings, with their defaults. Nothing that shares mail is on by default.
const DEFAULTS = {
  mentions: true, // @mentions in new messages
  field: "cc", // where a mentioned person is added
  moveMenu: true, // "Move Conversation To" in the message list
  reading: true, // one font and size for received emails
  jira: { address: "", projects: [] }, // links to Jira issues, once both are filled in
  assistant: false, // drafts and move proposals from Claude Code, through the local helper
};

export function getSettings() {
  return messenger.storage.local.get(DEFAULTS);
}
