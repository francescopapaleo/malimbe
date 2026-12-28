// SPDX-License-Identifier: GPL-3.0-or-later
// Helps connect calendars and contacts. Thunderbird has no official way for an add-on to add them, so this page
// gives the values to enter and opens the right place.
import { PROVIDERS } from "./providers.js";

const $ = (id) => document.getElementById(id);
const option = (value, label = value) => new Option(label, value);
let provider = null;

async function emails() {
  const accounts = await messenger.accounts.list(false);
  return [...new Set(accounts.flatMap((a) => a.identities.map((i) => i.email)).filter(Boolean))];
}

function show(chosen) {
  provider = chosen;
  $("steps").hidden = false;
  $("note").textContent = provider.note || "";
  $("country").replaceChildren(...provider.servers.map((s) => option(s.address, s.label)));
  $("country").hidden = provider.servers.length === 1;
  const country = navigator.language.split("-").pop().toLowerCase().replace("gb", "co.uk");
  const local = provider.servers.find((s) => s.address.endsWith(`.${country}`));
  if (local) $("country").value = local.address;
  $("address").value = $("country").value;
  $("username").textContent = provider.username;
  $("email-line").hidden = !provider.usernameIsEmail || !$("email").length;
  $("password").textContent = provider.password;
  $("link").hidden = !provider.link;
  $("link").textContent = provider.link?.label || "";
  $("copied").textContent = "";
}

for (const p of PROVIDERS) {
  const input = Object.assign(document.createElement("input"), { type: "radio", name: "provider", value: p.id });
  const label = document.createElement("label");
  label.append(input, ` ${p.name}`);
  input.addEventListener("change", () => show(p));
  $("providers").append(label);
}
$("country").addEventListener("change", () => ($("address").value = $("country").value));
$("link").addEventListener("click", () => messenger.windows.openDefaultBrowser(provider.link.url));
$("help").addEventListener("click", () => messenger.windows.openDefaultBrowser(provider.help));
for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    await navigator.clipboard.writeText($(button.dataset.copy).value);
    $("copied").textContent = "Copied.";
  });
}
for (const button of document.querySelectorAll("[data-space]")) {
  button.addEventListener("click", async () => {
    const [space] = await messenger.spaces.query({ isBuiltIn: true, name: button.dataset.space });
    await messenger.spaces.open(space.id);
  });
}
$("email").replaceChildren(...(await emails()).map((e) => option(e)));
