// SPDX-License-Identifier: GPL-3.0-or-later
// Finds and moves the messages of a conversation, wherever they are in the account.
// Messages in Sent help to find the others, but always stay in Sent.

// Messages in these folders are left alone, unless the user selected them.
const SKIP = ["trash", "junk", "drafts", "templates", "outbox"];

// "Re: Fwd: TR : Quote" -> "Quote"
function baseSubject(subject) {
  return String(subject || "")
    .replace(/^(\s*(re|r|fwd?|tr|rép|réf|aw|wg|rif|i|rv)\s*(\[\d+\])?\s*:)+/i, "")
    .trim();
}

function idsIn(values) {
  return (values || []).flatMap((v) => [...String(v).matchAll(/<([^<>\s]+)>/g)].map((m) => m[1]));
}

// Every message of a MessageList, which Thunderbird returns in pages.
export async function allMessages(list) {
  const out = [...list.messages];
  while (list.id) {
    list = await messenger.messages.continueList(list.id);
    out.push(...list.messages);
  }
  return out;
}

async function query(info) {
  return allMessages(await messenger.messages.query(info));
}

// Threads follow the reply headers. The subject only narrows down where to look: a message
// with the same subject but no reply link to the conversation is not part of it.
export async function findConversation(selected) {
  const accountId = [...new Set(selected.map((m) => m.folder && m.folder.accountId).filter(Boolean))];
  const found = new Map(); // message id -> header
  const links = new Map(); // message id -> its own Message-ID and the ones it refers to
  const known = new Set(); // Message-IDs of the conversation
  const candidates = new Map();
  const subjects = new Set();
  const lookedUp = new Set();

  const usable = (m) =>
    m.folder && !m.folder.isVirtual && !(m.folder.specialUse || []).some((u) => SKIP.includes(u));

  async function linksOf(m) {
    if (!links.has(m.id)) {
      const { headers = {} } = await messenger.messages.getFull(m.id);
      links.set(m.id, [m.headerMessageId, ...idsIn(headers.references), ...idsIn(headers["in-reply-to"])]);
    }
    return links.get(m.id);
  }

  async function add(m) {
    found.set(m.id, m);
    candidates.delete(m.id);
    for (const id of await linksOf(m)) if (id) known.add(id);
    const subject = baseSubject(m.subject);
    if (!subject || subjects.has(subject)) return;
    subjects.add(subject);
    for (const c of await query({ accountId, subject })) {
      if (!found.has(c.id) && usable(c) && baseSubject(c.subject) === subject) candidates.set(c.id, c);
    }
  }

  for (const m of selected) await add(m);
  for (let grew = true; grew; ) {
    grew = false;
    for (const c of [...candidates.values()]) {
      if ((await linksOf(c)).some((id) => known.has(id))) {
        await add(c);
        grew = true;
      }
    }
    // Earlier messages whose subject was different.
    for (const headerMessageId of [...known]) {
      if (lookedUp.has(headerMessageId)) continue;
      lookedUp.add(headerMessageId);
      if ([...found.values()].some((m) => m.headerMessageId === headerMessageId)) continue;
      for (const m of await query({ accountId, headerMessageId })) {
        if (!found.has(m.id) && usable(m)) {
          await add(m);
          grew = true;
        }
      }
    }
  }
  return [...found.values()];
}

const inSent = (m) => !!m.folder && (m.folder.specialUse || []).includes("sent");

// Returns how many messages were moved. Those in Sent or already in the folder stay there.
export async function moveConversation(selected, folderId) {
  const ids = (await findConversation(selected))
    .filter((m) => !inSent(m) && (!m.folder || m.folder.id !== folderId))
    .map((m) => m.id);
  if (!ids.length) return 0;
  try {
    await messenger.messages.move(ids, folderId, { isUserAction: true }); // can be undone
  } catch (e) {
    // Older versions of Thunderbird refuse the option before moving anything.
    if (!/isUserAction|Incorrect argument types/.test(String(e && e.message))) throw e;
    await messenger.messages.move(ids, folderId);
  }
  return ids.length;
}
