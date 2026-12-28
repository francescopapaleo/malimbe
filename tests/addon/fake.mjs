// SPDX-License-Identifier: GPL-3.0-or-later
// A small stand-in for Thunderbird's API: folders, messages, contacts and compose windows, in memory.
import { readFileSync } from "node:fs";

const event = () => {
  const listeners = [];
  return { listeners, addListener: (f) => listeners.push(f) };
};
const clone = (value) => structuredClone(value);

export const folder = (name, { account = "a", use = [], sub = [], ...rest } = {}) => ({
  id: `${account}/${name}`, name, path: `/${name}`, accountId: account, specialUse: use, isVirtual: false,
  subFolders: sub, ...rest,
});

let nextId = 1;
export const mail = (inFolder, mid, subject, refs = [], extra = {}) => ({
  id: nextId++, folder: inFolder, headerMessageId: mid, subject, author: "Ann <ann@acme.example>",
  date: new Date(1.7e12 + nextId * 1000), refs, ...extra,
});

export function fake({ folders = [], messages = [], contacts = [], pageSize = 2, stored = {} } = {}) {
  const flat = (list) => list.flatMap((f) => [f, ...flat(f.subFolders)]);
  const pages = new Map();
  const page = (list) => {
    const more = list.slice(pageSize);
    const id = more.length ? `page${pages.size}` : null;
    if (id) pages.set(id, more);
    return { id, messages: list.slice(0, pageSize) };
  };
  const calls = { moves: [], menus: [], notes: [], tabs: [] };
  const windows = new Map(); // compose tab -> details
  const accounts = [...new Set(flat(folders).map((f) => f.accountId))];
  const pause = () => new Promise((r) => setTimeout(r, 1)); // so that two edits at once can overlap
  const messenger = {
    accounts: {
      list: async () => accounts.map((id) => ({ id, name: `Account ${id}`, rootFolder: { id: `${id}/` } })),
      onCreated: event(), onDeleted: event(),
    },
    folders: {
      getSubFolders: async (root) => folders.filter((f) => root === `${f.accountId}/`),
      onCreated: event(), onRenamed: event(), onMoved: event(), onDeleted: event(),
    },
    messages: {
      query: async ({ accountId, subject, headerMessageId, folderId }) =>
        page(messages.filter((m) =>
          (!accountId || [accountId].flat().includes(m.folder.accountId)) &&
          (!subject || m.subject.toLowerCase().includes(subject.toLowerCase())) &&
          (!headerMessageId || m.headerMessageId === headerMessageId) &&
          (!folderId || m.folder.id === folderId))),
      continueList: async (id) => page(pages.get(id)),
      getHeaders: async (id) => {
        const { refs } = messages.find((m) => m.id === id);
        return refs.length ? { references: [refs.map((r) => `<${r}>`).join(" ")] } : {};
      },
      move: async (ids, to, options) => {
        calls.moves.push({ ids, to, options });
        for (const m of messages) if (ids.includes(m.id)) m.folder = flat(folders).find((f) => f.id === to);
      },
    },
    contacts: { quickSearch: async () => contacts },
    compose: {
      getComposeDetails: async (tab) => (await pause(), clone(windows.get(tab))),
      setComposeDetails: async (tab, patch) => (await pause(), void Object.assign(windows.get(tab), clone(patch))),
      onBeforeSend: event(),
    },
    composeScripts: { register: async () => ({ unregister: async () => {} }) },
    menus: {
      create: (item) => calls.menus.push(item),
      removeAll: async () => void (calls.menus.length = 0),
      onClicked: event(),
    },
    notifications: { create: async (n) => void calls.notes.push(n.message) },
    runtime: { onMessage: event(), getURL: (path) => `moz-extension://malimbe/${path}` },
    storage: { local: {
      get: async (keys) => (typeof keys === "string" ? { [keys]: stored[keys] } : { ...keys, ...stored }),
      set: async (values) => void Object.assign(stored, values),
    } },
    tabs: { create: async (t) => void calls.tabs.push(t), sendMessage: async () => {}, onRemoved: event() },
  };
  globalThis.messenger = messenger;
  return { messenger, calls, windows, stored, messages };
}

// Loads a module of the add-on from scratch, for the current fake.
let copies = 0;
export const load = (path) => import(`../../addon/${path}?copy=${++copies}`);
export const source = (path) => readFileSync(new URL(`../../addon/${path}`, import.meta.url), "utf-8");

// Sends a message to the add-on, and returns the answer of the one feature that takes it.
export function send({ messenger }, msg, sender = {}) {
  const answers = messenger.runtime.onMessage.listeners.map((f) => f(msg, sender)).filter((a) => a !== false);
  if (answers.length > 1) throw new Error(`${answers.length} features answered ${msg.type}`);
  return answers[0];
}
