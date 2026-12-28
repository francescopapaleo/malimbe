// SPDX-License-Identifier: GPL-3.0-or-later
import { getSettings } from "../background/settings.js";

// Thunderbird shows its own prompt for these: the first for readable emails, the others for the assistant.
const DISPLAY = { permissions: ["messagesModify"] };
const NEEDED = { permissions: ["nativeMessaging", "sensitiveDataUpload"] };
const $ = (id) => document.getElementById(id);

// Shows whether the helper is connected, and looks again while it isn't: it can take a moment to start.
let statusTimer = null;
async function showStatus() {
  clearTimeout(statusTimer);
  const { assistant } = await getSettings();
  const connected = assistant && (await messenger.runtime.sendMessage({ type: "assistant-status" }));
  $("status").textContent = !assistant ? "" : connected
    ? "Connected to the local helper."
    : "The local helper isn't connected. Run the Malimbe installer, then restart Thunderbird.";
  if (assistant && !connected) statusTimer = setTimeout(showStatus, 2000);
}

async function load() {
  const settings = await getSettings();
  for (const [id, permissions] of [["reading", DISPLAY], ["assistant", NEEDED]]) {
    if (settings[id] && !(await messenger.permissions.contains(permissions))) {
      settings[id] = false; // the permission was taken back in the add-ons manager
      await messenger.storage.local.set({ [id]: false });
    }
  }
  for (const id of ["mentions", "moveMenu", "reading", "assistant"]) $(id).checked = settings[id];
  for (const input of document.querySelectorAll("input[name=field]")) input.checked = input.value === settings.field;
  showStatus();
}

for (const id of ["mentions", "moveMenu"]) {
  $(id).addEventListener("change", () => messenger.storage.local.set({ [id]: $(id).checked }));
}
for (const input of document.querySelectorAll("input[name=field]")) {
  input.addEventListener("change", () => messenger.storage.local.set({ field: input.value }));
}

$("reading").addEventListener("change", async () => {
  if ($("reading").checked && !(await messenger.permissions.request(DISPLAY))) $("reading").checked = false;
  await messenger.storage.local.set({ reading: $("reading").checked });
  if (!$("reading").checked) await messenger.permissions.remove(DISPLAY);
});

$("assistant").addEventListener("change", async () => {
  if ($("assistant").checked) {
    $("assistant").checked = false; // on only once the user agrees below
    $("consent").hidden = false;
    $("agree").focus();
    return;
  }
  await messenger.storage.local.set({ assistant: false });
  await messenger.permissions.remove(NEEDED);
  showStatus();
});

$("agree").addEventListener("click", async () => {
  if (!(await messenger.permissions.request(NEEDED))) return;
  await messenger.storage.local.set({ assistant: true });
  $("consent").hidden = true;
  $("assistant").checked = true;
  setTimeout(showStatus, 1500);
});

$("cancel").addEventListener("click", () => {
  $("consent").hidden = true;
  $("assistant").focus();
});

load();
