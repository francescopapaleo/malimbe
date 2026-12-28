// SPDX-License-Identifier: GPL-3.0-or-later
// Readable emails: one font and size for the messages you receive.
import { openEmails } from "./open-emails.js";

const STYLE = "/reading/mail.css";
let registered = null;

export async function setReading(on) {
  if (on && !registered) {
    registered = await messenger.messageDisplayScripts.register({ css: [{ file: STYLE }] });
    await openEmails("insertCSS", STYLE);
  } else if (!on && registered) {
    await registered.unregister();
    registered = null;
    await openEmails("removeCSS", STYLE);
  }
}
