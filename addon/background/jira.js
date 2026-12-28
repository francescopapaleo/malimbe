// SPDX-License-Identifier: GPL-3.0-or-later
// Jira links: on once the settings have an address and project keys. The script follows later changes by itself.
import { openEmails } from "./open-emails.js";

const SCRIPT = "/jira/message.js";
let registered = null;

export async function setJira({ address, projects }) {
  const on = !!address && projects.length > 0;
  if (on && !registered) {
    registered = await messenger.messageDisplayScripts.register({ js: [{ file: SCRIPT }] });
    await openEmails("executeScript", SCRIPT);
  } else if (!on && registered) {
    await registered.unregister();
    registered = null;
  }
}
