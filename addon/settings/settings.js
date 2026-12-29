// SPDX-License-Identifier: GPL-3.0-or-later
import { getSettings } from "../background/settings.js";

const $ = (id) => document.getElementById(id);

async function load() {
  const settings = await getSettings();
  for (const id of ["mentions", "moveMenu", "reading"]) $(id).checked = settings[id];
  for (const input of document.querySelectorAll("input[name=field]")) input.checked = input.value === settings.field;
}

for (const id of ["mentions", "moveMenu", "reading"]) {
  $(id).addEventListener("change", () => messenger.storage.local.set({ [id]: $(id).checked }));
}
for (const input of document.querySelectorAll("input[name=field]")) {
  input.addEventListener("change", () => messenger.storage.local.set({ field: input.value }));
}

load();
