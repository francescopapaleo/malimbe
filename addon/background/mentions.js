// SPDX-License-Identifier: GPL-3.0-or-later
// @mentions: finds contacts, and keeps the recipients in step with the mentions in a message.
import { getSettings } from "./settings.js";

const MAX_RESULTS = 8;

let registered = null;

export async function setMentions(on) {
  if (on && !registered) {
    registered = await messenger.composeScripts.register({
      js: [{ file: "/mentions/compose.js" }],
      css: [{ file: "/mentions/compose.css" }],
    });
  } else if (!on && registered) {
    await registered.unregister();
    registered = null;
  }
}

// ---- contacts -------------------------------------------------------------

function fromVCard(vcard) {
  const unfold = vcard.replace(/\r?\n[ \t]/g, "");
  const fn = (unfold.match(/^FN[^:\n]*:(.*)$/im) || [])[1];
  const emails = [...unfold.matchAll(/^EMAIL[^:\n]*:(.*)$/gim)].map((m) => m[1].trim());
  return { name: fn ? fn.replace(/\\,/g, ",").trim() : "", emails };
}

function contactEntries(node) {
  const p = node.properties || {};
  let name = p.DisplayName || [p.FirstName, p.LastName].filter(Boolean).join(" ");
  let emails = [p.PrimaryEmail, p.SecondEmail].filter(Boolean);
  const vcard = node.vCard || p.vCard;
  if (vcard) {
    const v = fromVCard(vcard);
    name = name || v.name;
    if (!emails.length) emails = v.emails;
  }
  return emails.map((email) => ({ name: name || email.split("@")[0], email }));
}

function norm(s) {
  return (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

async function search(query) {
  const words = norm(query).split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  let nodes = [];
  try {
    nodes = await messenger.contacts.quickSearch(words[0]);
  } catch (e) {
    console.error("Mentions: contact search failed", e);
    return [];
  }
  const seen = new Set();
  const out = [];
  for (const node of nodes) {
    for (const c of contactEntries(node)) {
      const key = c.email.toLowerCase();
      if (seen.has(key)) continue;
      const hay = norm(c.name + " " + c.email);
      if (!words.every((w) => hay.includes(w))) continue;
      seen.add(key);
      out.push(c);
    }
  }
  // names starting with the query first, then alphabetical
  const q = norm(query);
  out.sort((a, b) => {
    const sa = norm(a.name).startsWith(q) ? 0 : 1;
    const sb = norm(b.name).startsWith(q) ? 0 : 1;
    return sa - sb || a.name.localeCompare(b.name);
  });
  return out.slice(0, MAX_RESULTS);
}

// ---- recipients -----------------------------------------------------------

function emailOf(recipient) {
  if (typeof recipient !== "string") return null;
  const m = recipient.match(/<([^>]+)>/);
  return (m ? m[1] : recipient).trim().toLowerCase();
}

// Recipients this add-on added, per compose tab:
// tabId -> Map(email -> { entry, field, active })
// Only these are ever removed, so people you added by hand are never touched.
const tracked = new Map();
// Serialise edits per tab so concurrent get/setComposeDetails calls can't overwrite each other.
const queues = new Map();

function enqueue(tabId, fn) {
  const next = (queues.get(tabId) || Promise.resolve()).then(fn, fn);
  queues.set(tabId, next.catch(() => {}));
  return next;
}

function tabMap(tabId) {
  if (!tracked.has(tabId)) tracked.set(tabId, new Map());
  return tracked.get(tabId);
}

async function insertRecipient(tabId, field, entry) {
  const details = await messenger.compose.getComposeDetails(tabId);
  const email = emailOf(entry);
  const all = [...(details.to || []), ...(details.cc || []), ...(details.bcc || [])];
  if (all.some((r) => emailOf(r) === email)) return false;
  await messenger.compose.setComposeDetails(tabId, { [field]: [...(details[field] || []), entry] });
  return true;
}

async function removeRecipient(tabId, field, email) {
  const details = await messenger.compose.getComposeDetails(tabId);
  const list = details[field] || [];
  const kept = list.filter((r) => emailOf(r) !== email);
  if (kept.length !== list.length) await messenger.compose.setComposeDetails(tabId, { [field]: kept });
}

async function addRecipient(tabId, name, email) {
  const { field } = await getSettings();
  const target = field === "to" ? "to" : "cc";
  const safeName = name.replace(/["\\]/g, "");
  const entry = safeName && safeName !== email ? `"${safeName}" <${email}>` : email;
  const key = email.toLowerCase();
  const map = tabMap(tabId);
  if (map.has(key)) {
    // mentioned before in this message: make sure it's (back) in its field
    const t = map.get(key);
    if (!t.active) {
      await insertRecipient(tabId, t.field, t.entry);
      t.active = true;
    }
    return { added: false };
  }
  const added = await insertRecipient(tabId, target, entry);
  if (added) map.set(key, { entry, field: target, active: true });
  return { added, field: target };
}

// The compose script reports every mention email still in the message body.
async function syncMentions(tabId, emails) {
  const present = new Set(emails.map((e) => e.toLowerCase()));
  const map = tabMap(tabId);
  for (const [email, t] of map) {
    if (t.active && !present.has(email)) {
      await removeRecipient(tabId, t.field, email);
      t.active = false;
    } else if (!t.active && present.has(email)) {
      // mention came back (e.g. Undo): restore the recipient
      await insertRecipient(tabId, t.field, t.entry);
      t.active = true;
    }
  }
}

messenger.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type === "search") return search(msg.query);
  if (!sender.tab) return false;
  const tabId = sender.tab.id;
  if (msg.type === "add") return enqueue(tabId, () => addRecipient(tabId, msg.name, msg.email));
  if (msg.type === "sync") return enqueue(tabId, () => syncMentions(tabId, msg.emails || []));
  return false;
});

messenger.tabs.onRemoved.addListener((tabId) => {
  tracked.delete(tabId);
  queues.delete(tabId);
});

// Make sure the suggestion popup can never end up in a sent message.
messenger.compose.onBeforeSend.addListener(async (tab) => {
  try {
    await messenger.tabs.sendMessage(tab.id, { type: "cleanup" });
  } catch (e) {
    // compose script not reachable (e.g. plain-text editor not loaded); nothing to clean
  }
  return {};
});
