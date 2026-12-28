// SPDX-License-Identifier: GPL-3.0-or-later
// Readable emails: one font and size for the messages you receive.
let registered = null;

export async function setReading(on) {
  const allowed = await messenger.permissions.contains({ permissions: ["messagesModify"] });
  if (on && allowed && !registered) {
    registered = await messenger.messageDisplayScripts.register({ css: [{ file: "/reading/mail.css" }] });
  } else if (!(on && allowed) && registered) {
    await registered.unregister();
    registered = null;
  }
}
