// SPDX-License-Identifier: GPL-3.0-or-later
// Registering a style or script only affects emails opened later. This applies a change to the ones already open.
export async function openEmails(change, file) {
  for (const tab of await messenger.tabs.query({})) {
    if (!["mail", "messageDisplay"].includes(tab.type)) continue;
    await messenger.tabs[change](tab.id, { file }).catch(() => {}); // no email in this tab
  }
}
