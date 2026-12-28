// SPDX-License-Identifier: GPL-3.0-or-later
// The "Move Conversation To" menu of the message list.
import { allMessages, moveConversation } from "./conversation.js";

const ROOT = "move-conversation";
const MAX_RECENT = 5;
const names = new Map(); // folder id -> name
let enabled = false;

function item(id, parentId, title, extra = {}) {
  messenger.menus.create({ id, parentId, title: title.replace(/&/g, "&&"), contexts: ["message_list"], ...extra });
}

const canReceive = (f) => !f.isVirtual && !(f.specialUse || []).includes("outbox");

function addFolders(folders, parentId) {
  for (const f of folders.filter(canReceive)) {
    names.set(f.id, f.name);
    const children = (f.subFolders || []).filter(canReceive);
    if (!children.length) {
      item(`to:${f.id}`, parentId, f.name);
      continue;
    }
    item(`in:${f.id}`, parentId, f.name);
    item(`to:${f.id}`, `in:${f.id}`, "Move Here");
    item(`sep:${f.id}`, `in:${f.id}`, "", { type: "separator" });
    addFolders(children, `in:${f.id}`);
  }
}

async function buildMenu() {
  if (!enabled) {
    await messenger.menus.removeAll();
    return;
  }
  const { recent = [] } = await messenger.storage.local.get("recent");
  const accounts = [];
  for (const account of await messenger.accounts.list(false)) {
    accounts.push([account, await messenger.folders.getSubFolders(account.rootFolder.id, true)]);
  }
  await messenger.menus.removeAll();
  names.clear();
  item(ROOT, undefined, "Move Conversation To");
  // Recent folders come first, so their names are read before the accounts are added.
  const all = new Map();
  const collect = (folders) => {
    for (const f of folders) {
      all.set(f.id, f.name);
      collect(f.subFolders || []);
    }
  };
  for (const [, folders] of accounts) collect(folders);
  const shown = recent.filter((id) => all.has(id));
  for (const id of shown) item(`recent:${id}`, ROOT, all.get(id));
  if (shown.length) item("sep:recent", ROOT, "", { type: "separator" });
  for (const [account, folders] of accounts) {
    if (!folders.some(canReceive)) continue;
    item(`account:${account.id}`, ROOT, account.name);
    addFolders(folders, `account:${account.id}`);
  }
}

// Several folder events can arrive together: rebuild once, and never twice at the same time.
let timer = null;
let building = Promise.resolve();
function refreshMenu() {
  clearTimeout(timer);
  timer = setTimeout(() => {
    building = building.then(buildMenu).catch((e) => console.error("Move Conversation: menu", e));
  }, 300);
}

function notify(message) {
  return messenger.notifications.create({ type: "basic", title: "Move Conversation", message });
}

messenger.menus.onClicked.addListener(async (info) => {
  const match = /^(?:to|recent):(.+)$/s.exec(String(info.menuItemId));
  if (!match || !info.selectedMessages) return;
  const folderId = match[1];
  const name = names.get(folderId);
  try {
    const count = await moveConversation(await allMessages(info.selectedMessages), folderId);
    await notify(
      count ? `${count} message${count > 1 ? "s" : ""} moved to ${name}.` : `Nothing to move: the conversation is already in ${name}. Messages in Sent stay there.`
    );
    const { recent = [] } = await messenger.storage.local.get("recent");
    await messenger.storage.local.set({
      recent: [folderId, ...recent.filter((id) => id !== folderId)].slice(0, MAX_RECENT),
    });
    refreshMenu();
  } catch (e) {
    console.error("Move Conversation", e);
    notify(`Some messages may not have moved to ${name}. Check the conversation and try again. (${e.message})`);
  }
});

for (const event of ["onCreated", "onRenamed", "onMoved", "onDeleted"]) {
  messenger.folders[event].addListener(refreshMenu);
}
messenger.accounts.onCreated.addListener(refreshMenu);
messenger.accounts.onDeleted.addListener(refreshMenu);

export function setMoveMenu(on) {
  if (on === enabled) return;
  enabled = on;
  refreshMenu();
}
