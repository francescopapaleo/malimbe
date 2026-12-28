// SPDX-License-Identifier: GPL-3.0-or-later
// Proposals to move messages. The assistant sends a list; it opens in a tab (assistant/proposal.html) where the
// user unticks what they disagree with and clicks Move. Only that page moves messages.

const MAX_MESSAGES = 2000;
const proposals = new Map(); // id -> { rows, results }
let lastProposal = 0;

const flatten = (folders) => folders.flatMap((f) => [f, ...flatten(f.subFolders || [])]);
const hasUse = (f, ...uses) => (f.specialUse || []).some((u) => uses.includes(u));
// Sent, Drafts, Trash, Junk… are never a source or a destination.
const allowed = (f) => !f.isVirtual && !hasUse(f, "sent", "drafts", "templates", "outbox", "trash", "junk");

async function folderMessages(folderId) {
  let list = await messenger.messages.query({ folderId });
  const out = [...list.messages];
  while (list.id) {
    list = await messenger.messages.continueList(list.id);
    out.push(...list.messages);
  }
  return out;
}

// "Inbox", a folder name, or a path such as "Clients/Acme". Null if there is no such folder.
function findFolder(folders, to) {
  if (to.toLowerCase() === "inbox") return folders.find((f) => hasUse(f, "inbox")) || null;
  const wanted = to.replace(/^\/+|\/+$/g, "").toLowerCase();
  const byPath = folders.filter((f) => f.path.replace(/^\/+/, "").toLowerCase() === wanted);
  const matches = byPath.length ? byPath : folders.filter((f) => f.name.toLowerCase() === wanted);
  if (matches.length > 1) throw new Error(`Several folders are called "${to}": give the path, such as "Parent/${to}"`);
  if (matches.length && !allowed(matches[0])) throw new Error(`Messages can't be moved to "${matches[0].name}"`);
  return matches[0] || null;
}

export async function proposeMoves({ moves }) {
  if (!Array.isArray(moves) || !moves.length) throw new Error("'moves' is required");
  const wanted = new Set();
  for (const m of moves) {
    if (!m || typeof m.to !== "string" || !m.to.trim() || !Array.isArray(m.message_ids)) {
      throw new Error("Each move needs 'to' and 'message_ids'");
    }
    for (const id of m.message_ids) {
      if (wanted.has(id)) throw new Error(`Message listed twice: <${id}>`);
      wanted.add(id);
    }
  }
  if (wanted.size > MAX_MESSAGES) throw new Error(`Too many messages (${wanted.size}, the limit is ${MAX_MESSAGES})`);

  // Where the messages are now, according to Thunderbird.
  const accounts = new Map(); // account id -> { root, folders }
  const places = new Map(); // Message-ID -> [{ message, folder }]
  const skipped = new Set(); // found only in Sent, Trash…
  for (const account of await messenger.accounts.list(false)) {
    const folders = flatten(await messenger.folders.getSubFolders(account.rootFolder.id, true));
    accounts.set(account.id, { root: account.rootFolder.id, folders });
    for (const folder of folders.filter((f) => !f.isVirtual)) {
      for (const message of await folderMessages(folder.id)) {
        const id = message.headerMessageId;
        if (!wanted.has(id)) continue;
        if (!allowed(folder)) {
          skipped.add(id);
          continue;
        }
        if (!places.has(id)) places.set(id, []);
        places.get(id).push({ message, folder });
      }
    }
  }

  const rows = [];
  const newFolders = new Set();
  let alreadyThere = 0;
  for (const { title, to, why, message_ids } of moves) {
    const found = message_ids.flatMap((id) => places.get(id) || []);
    for (const accountId of new Set(found.map((p) => p.folder.accountId))) {
      const { root, folders } = accounts.get(accountId);
      const target = findFolder(folders, to.trim());
      if (!target && /[/\\]/.test(to)) throw new Error(`No folder "${to}". New folders can only be created at the top level`);
      const inAccount = found.filter((p) => p.folder.accountId === accountId);
      const toMove = inAccount.filter((p) => !target || p.folder.id !== target.id);
      alreadyThere += inAccount.length - toMove.length;
      if (!toMove.length) continue;
      if (!target) newFolders.add(to.trim());
      rows.push({
        title: title || toMove[0].message.subject || "(no subject)",
        why: why || "",
        to: target ? { id: target.id, name: target.name } : { name: to.trim(), root },
        messages: toMove
          .sort((a, b) => a.message.date - b.message.date)
          .map(({ message, folder }) => ({
            id: message.id,
            date: message.date.getTime(),
            author: message.author,
            subject: message.subject,
            folder: folder.name,
          })),
      });
    }
  }
  const summary = {
    conversations: rows.length,
    messages: rows.reduce((n, r) => n + r.messages.length, 0),
    new_folders: [...newFolders],
    already_there: alreadyThere,
    left_in_sent_trash_or_drafts: [...skipped].filter((id) => !places.has(id)).length,
    not_found: [...wanted].filter((id) => !places.has(id) && !skipped.has(id)).length,
    waiting_for_approval: rows.length > 0,
  };
  if (rows.length) {
    const id = ++lastProposal;
    proposals.set(id, { rows, results: rows.map(() => "waiting") });
    await messenger.tabs.create({ url: `/assistant/proposal.html?id=${id}` });
  }
  return summary;
}

// What the user did with the latest proposal.
export function movesStatus() {
  const proposal = proposals.get(lastProposal);
  if (!proposal) return { proposal: null };
  return {
    conversations: proposal.rows.map((r, i) => ({
      title: r.title,
      to: r.to.name,
      messages: r.messages.length,
      result: proposal.results[i],
    })),
  };
}

// From proposal.html only: other add-ons and the helper can't reach this listener.
// Not async: a promise would answer the messages meant for the other features too.
messenger.runtime.onMessage.addListener((msg, sender) => {
  if (!sender.url?.startsWith(messenger.runtime.getURL("assistant/proposal.html"))) return false;
  const proposal = proposals.get(msg.id);
  if (msg.type === "proposal-get") {
    return Promise.resolve(proposal ? { rows: proposal.rows, results: proposal.results } : null);
  }
  if (msg.type === "proposal-result" && proposal) proposal.results[msg.row] = msg.result;
  return false;
});
