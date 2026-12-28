// SPDX-License-Identifier: GPL-3.0-or-later
import { getSettings } from "../background/settings.js";
import { projectKeys, siteAddress } from "../jira/address.js";

// Thunderbird shows its own prompt for these, when the assistant is turned on.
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
  if (settings.assistant && !(await messenger.permissions.contains(NEEDED))) {
    settings.assistant = false; // the permission was taken back in the add-ons manager
    await messenger.storage.local.set({ assistant: false });
  }
  for (const id of ["mentions", "moveMenu", "reading", "assistant"]) $(id).checked = settings[id];
  for (const input of document.querySelectorAll("input[name=field]")) input.checked = input.value === settings.field;
  $("jira-address").value = settings.jira.address;
  $("jira-projects").value = settings.jira.projects.join(", ");
  showStatus();
}

for (const id of ["mentions", "moveMenu", "reading"]) {
  $(id).addEventListener("change", () => messenger.storage.local.set({ [id]: $(id).checked }));
}
for (const input of document.querySelectorAll("input[name=field]")) {
  input.addEventListener("change", () => messenger.storage.local.set({ field: input.value }));
}

async function saveJira() {
  const address = siteAddress($("jira-address").value);
  const projects = projectKeys($("jira-projects").value);
  $("jira-status").textContent =
    address === null ? "This isn't the address of a Jira site. It looks like company.atlassian.net, and uses https."
    : projects === null ? "A project key has capital letters and numbers only, such as WEB. Separate several with commas."
    : address && !projects.length ? "Add your project keys to turn on the links."
    : projects.length && !address ? "Add the address of your Jira to turn on the links."
    : "";
  if (address === null || projects === null) return; // keep what was saved
  await messenger.storage.local.set({ jira: { address, projects } });
  $("jira-address").value = address;
  $("jira-projects").value = projects.join(", ");
}
for (const id of ["jira-address", "jira-projects"]) $(id).addEventListener("change", saveJira);

$("accounts").addEventListener("click", () => messenger.tabs.create({ url: "/accounts/accounts.html" }));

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
