// SPDX-License-Identifier: GPL-3.0-or-later
// Readable emails: one font and size for the messages you receive.
const STYLE = { file: "/reading/mail.css" };
let registered = null;

// Registering only affects emails opened later: this changes the ones that are open already.
async function openEmails(change) {
  for (const tab of await messenger.tabs.query({})) {
    if (!["mail", "messageDisplay"].includes(tab.type)) continue;
    await messenger.tabs[change](tab.id, STYLE).catch(() => {}); // no email in this tab
  }
}

export async function setReading(on) {
  if (on && !registered) {
    registered = await messenger.messageDisplayScripts.register({ css: [STYLE] });
    await openEmails("insertCSS");
  } else if (!on && registered) {
    await registered.unregister();
    registered = null;
    await openEmails("removeCSS");
  }
}
