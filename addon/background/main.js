// SPDX-License-Identifier: GPL-3.0-or-later
// Turns each feature on or off, following the settings.
import { isConnected, setAssistant } from "./assistant.js";
import { onButton } from "./button.js";
import { setJira } from "./jira.js";
import { setMentions } from "./mentions.js";
import { setMoveMenu } from "./move-menu.js";
import { setReading } from "./reading.js";
import { getSettings } from "./settings.js";

async function apply() {
  const s = await getSettings();
  const steps = {
    mentions: setMentions, moveMenu: setMoveMenu, reading: setReading, jira: setJira, assistant: setAssistant,
  };
  for (const [name, set] of Object.entries(steps)) {
    try {
      await set(s[name]);
    } catch (e) {
      console.error(`Malimbe: ${name}`, e); // one broken feature must not stop the others
    }
  }
}

// One change at a time, in order.
let applying = Promise.resolve();
const applySoon = () => (applying = applying.then(apply));

messenger.storage.onChanged.addListener(applySoon);
messenger.permissions.onAdded.addListener(applySoon);
messenger.permissions.onRemoved.addListener(applySoon);
messenger.browserAction.onClicked.addListener(onButton);
messenger.runtime.onMessage.addListener((msg) => {
  if (msg.type === "assistant-status") return Promise.resolve(isConnected());
  return false;
});
messenger.runtime.onInstalled.addListener(async ({ reason }) => {
  if (reason !== "install") return;
  // A new add-on can start before Thunderbird's window does.
  for (let i = 0; i < 60 && !(await messenger.windows.getAll({ windowTypes: ["normal"] })).length; i++) {
    await new Promise((r) => setTimeout(r, 500));
  }
  messenger.runtime.openOptionsPage();
});
applySoon();
