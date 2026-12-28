// SPDX-License-Identifier: GPL-3.0-or-later
// Receives draft requests from the local helper (native messaging) and prepares drafts in
// Thunderbird. Deliberately has no "send" command and no compose.send permission: sending is
// always the user's click. Moves are only proposed (moves.js): no command can approve them.
// Off until the user turns the assistant on in the settings.
import { movesStatus, proposeMoves } from "./moves.js";

const HOST = "malimbe_bridge";
let port = null;
let retry = null;
let retryMs = 2000;

export async function setAssistant(on) {
  const allowed = await messenger.permissions.contains({ permissions: ["nativeMessaging"] });
  clearTimeout(retry);
  if (on && allowed) {
    if (!port) connect();
  } else if (port) {
    const old = port;
    port = null;
    connected = false;
    old.disconnect();
  }
}

export const isConnected = () => connected;
let connected = false;

function connect() {
  const p = messenger.runtime.connectNative(HOST);
  port = p;
  p.onMessage.addListener(async (msg) => {
    if (msg.type === "hello") {
      retryMs = 2000;
      connected = true;
      return;
    }
    let res;
    try {
      res = { id: msg.id, ok: true, result: await handle(msg.cmd, msg.args || {}) };
    } catch (e) {
      res = { id: msg.id, ok: false, error: String((e && e.message) || e) };
    }
    try {
      p.postMessage(res);
    } catch (e) {
      console.warn("Malimbe: could not answer the helper", e);
    }
  });
  p.onDisconnect.addListener(() => {
    if (port !== p) return;
    connected = false;
    console.warn("Malimbe: helper disconnected", p.error && p.error.message);
    port = null;
    retry = setTimeout(connect, retryMs);
    retryMs = Math.min(retryMs * 2, 60000);
  });
}

async function handle(cmd, a) {
  switch (cmd) {
    case "ping":
      return {
        bridge: messenger.runtime.getManifest().version,
        thunderbird: (await messenger.runtime.getBrowserInfo()).version,
      };
    case "reply":
      return draftReply(a);
    case "forward":
      return draftForward(a);
    case "new":
      return draftNew(a);
    case "propose_moves":
      return proposeMoves(a);
    case "moves_status":
      return movesStatus();
    default:
      throw new Error(`Unknown command: ${cmd}`);
  }
}

// ---- helpers ------------------------------------------------------------------

async function findMessage(messageId) {
  const mid = String(messageId || "").trim().replace(/^<|>$/g, "");
  if (!mid) throw new Error("message_id is required");
  const list = await messenger.messages.query({ headerMessageId: mid });
  const msgs = (list && list.messages) || [];
  if (!msgs.length) throw new Error(`Message not found in Thunderbird: <${mid}>`);
  const isTrash = (m) => m.folder && (m.folder.type === "trash" || (m.folder.specialUse || []).includes("trash"));
  return msgs.find((m) => !isTrash(m)) || msgs[0];
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// Wait until Thunderbird has finished inserting quote and signature.
async function settledDetails(tabId) {
  let prev = null;
  let d = null;
  for (let i = 0; i < 25; i++) {
    d = await messenger.compose.getComposeDetails(tabId);
    const cur = d.isPlainText ? d.plainTextBody : d.body;
    if (cur && cur === prev) return d;
    prev = cur;
    await sleep(200);
  }
  return d;
}

function escapeHtml(s) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function textToHtml(text) {
  return text
    .replace(/\r\n/g, "\n")
    .trim()
    .split(/\n{2,}/)
    .map((p) => `<p>${escapeHtml(p).replace(/\n/g, "<br>")}</p>`)
    .join("\n");
}

async function insertBody(tabId, a) {
  const d = await settledDetails(tabId);
  const text = String(a.body || "");
  if (!text.trim()) return d;
  if (d.isPlainText) {
    const plain = a.html ? text.replace(/<[^>]+>/g, "") : text;
    await messenger.compose.setComposeDetails(tabId, {
      plainTextBody: plain.trim() + "\n\n" + (d.plainTextBody || ""),
    });
  } else {
    const html = a.html ? text : textToHtml(text);
    const body = d.body || "<html><body></body></html>";
    const re = /<body[^>]*>/i;
    const merged = re.test(body) ? body.replace(re, (m) => m + html) : html + body;
    await messenger.compose.setComposeDetails(tabId, { body: merged });
  }
  return messenger.compose.getComposeDetails(tabId);
}

function list(v) {
  if (!v) return [];
  return Array.isArray(v) ? v : [v];
}

async function addRecipients(tabId, a) {
  if (!a.add_to && !a.add_cc) return;
  const d = await messenger.compose.getComposeDetails(tabId);
  const patch = {};
  if (a.add_to) patch.to = [...(d.to || []), ...list(a.add_to)];
  if (a.add_cc) patch.cc = [...(d.cc || []), ...list(a.add_cc)];
  await messenger.compose.setComposeDetails(tabId, patch);
}

async function finish(tab, a) {
  await addRecipients(tab.id, a);
  const d = await insertBody(tab.id, a);
  const saved = await messenger.compose.saveMessage(tab.id, { mode: "draft" });
  return {
    subject: d.subject,
    to: d.to,
    cc: d.cc,
    bcc: d.bcc,
    saved_to_drafts: !!(saved && saved.messages && saved.messages.length),
    window_open: true,
  };
}

// ---- commands -------------------------------------------------------------------

async function draftReply(a) {
  const msg = await findMessage(a.message_id);
  const tab = await messenger.compose.beginReply(msg.id, a.all ? "replyToAll" : "replyToSender");
  return finish(tab, a);
}

async function draftForward(a) {
  const msg = await findMessage(a.message_id);
  const tab = await messenger.compose.beginForward(msg.id, "forwardInline", {
    to: list(a.to),
    cc: list(a.cc),
  });
  return finish(tab, { ...a, add_to: null, add_cc: null });
}

async function draftNew(a) {
  if (!list(a.to).length) throw new Error("'to' is required");
  const tab = await messenger.compose.beginNew({
    to: list(a.to),
    cc: list(a.cc),
    bcc: list(a.bcc),
    subject: a.subject || "",
  });
  return finish(tab, { ...a, add_to: null, add_cc: null });
}
