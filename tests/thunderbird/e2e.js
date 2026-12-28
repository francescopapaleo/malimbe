// SPDX-License-Identifier: GPL-3.0-or-later
// Runs inside a copy of the add-on, in a throwaway Thunderbird profile. Started by run.py, never packaged.
import { findConversation, moveConversation } from "./conversation.js";
import { movesStatus, proposeMoves } from "./moves.js";

const report = (line) => window.dump(`MALIMBE-E2E ${line}\n`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const same = (actual, expected, what) => {
  const [a, e] = [actual, expected].map((v) => JSON.stringify(v));
  if (a !== e) throw new Error(`${what}: expected ${e}, got ${a}`);
};
async function until(what, check) {
  for (let i = 0; i < 100; i++) {
    const value = await check();
    if (value) return value;
    await sleep(100);
  }
  throw new Error(`Waited too long: ${what}`);
}

const all = async (folder) => (await messenger.messages.query({ folderId: folder.id })).messages;
const ids = async (folder) => (await all(folder)).map((m) => m.headerMessageId.split("@")[0]).sort();
const flat = (list) => list.flatMap((f) => [f, ...flat(f.subFolders || [])]);
let account, inbox, sent, acme;

async function add(folder, mid, subject, refs = "") {
  const text = [
    `Message-ID: <${mid}@test.example>`, "Date: Mon, 02 Mar 2026 10:00:00 +0000", "From: Ann <ann@acme.example>",
    "To: me@example.com", `Subject: ${subject}`, ...(refs ? [`References: <${refs}@test.example>`] : []),
    "Content-Type: text/plain", "", "Hello", "",
  ].join("\r\n");
  await messenger.messages.import(new File([text], `${mid}.eml`, { type: "message/rfc822" }), folder.id);
}

const tests = {
  async "folders and mail are ready"() {
    account = await until("account", async () => (await messenger.accounts.list(true)).find((a) => a.type === "pop3"));
    const folders = () => messenger.folders.getSubFolders(account.rootFolder.id, true).then(flat);
    const use = (name) => async () => (await folders()).find((f) => f.specialUse.includes(name));
    inbox = await until("Inbox", use("inbox"));
    sent = await until("Sent", use("sent"));
    acme = await messenger.folders.create(account.rootFolder.id, "Acme");
    await add(inbox, "1", "Quote");
    await add(sent, "2", "Re: Quote", "1");
    await add(inbox, "3", "Re: Quote", "2");
    await add(inbox, "4", "Quote");
  },
  async "a conversation moves, and replies stay in Sent"() {
    const [first] = (await messenger.messages.query({ headerMessageId: "1@test.example" })).messages;
    same((await findConversation([first])).length, 3, "found");
    same(await moveConversation([first], acme.id), 2, "moved");
    await until("the move", async () => (await all(acme)).length === 2);
    same(await ids(acme), ["1", "3"], "Acme");
    same(await ids(sent), ["2"], "Sent");
    same(await ids(inbox), ["4"], "the other Quote stays");
  },
  async "a proposal waits for the click on Move"() {
    await proposeMoves({ moves: [{ to: "Fairs", message_ids: ["4@test.example"] }] });
    const page = await until("the page", () =>
      messenger.extension.getViews().find((w) => w.location.pathname === "/assistant/proposal.html"));
    const button = await until("Move", () => {
      const b = page.document.getElementById("move");
      return b && !b.disabled && b;
    });
    await sleep(500);
    same((await all(inbox)).length, 1, "nothing moved yet");
    button.click();
    await until("the result", () => movesStatus().conversations[0].result === "moved");
    await until("the move", async () => (await all(inbox)).length === 0);
  },
  async "a mention is suggested, added to Cc, and removed with its text"() {
    const book = await messenger.addressBooks.create({ name: "Test" });
    await messenger.contacts.create(book, null, { DisplayName: "José Pérez", PrimaryEmail: "jose@acme.example" });
    const tab = await messenger.compose.beginNew({ to: ["Zoe <zoe@acme.example>"], subject: "Test", body: "<p>.</p>", isPlainText: false });
    const run = (code) => messenger.tabs.executeScript(tab.id, { code }).then(([r]) => r).catch(() => null);
    const cc = async () => (await messenger.compose.getComposeDetails(tab.id)).cc;
    await until("the editor", () => run("!!document.body"));
    await sleep(1000);
    await run(`{
      const text = document.createTextNode("Hello @jos");
      document.body.prepend(text);
      getSelection().collapse(text, text.length);
      document.dispatchEvent(new Event("input"));
    }`);
    await until("the suggestion", () => run(`document.querySelector("#tbm-mention-popup .tbm-email")?.textContent === "jose@acme.example"`));
    await run(`document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true })); true`);
    await until("Cc", async () => (await cc()).length === 1);
    same(await run(`document.querySelector("a.tbm-mention").textContent`), "@José Pérez", "the mention");
    same(await run(`!!document.getElementById("tbm-mention-popup")`), false, "the list is closed");
    await run(`document.querySelector("a.tbm-mention").remove(); document.dispatchEvent(new Event("input")); true`);
    await until("Cc without it, even right after adding it", async () => (await cc()).length === 0);
    same((await messenger.compose.getComposeDetails(tab.id)).to.length, 1, "To is untouched");
  },
};

for (const [name, run] of Object.entries(tests)) {
  try {
    await run();
    report(`ok ${name}`);
  } catch (e) {
    report(`FAILED ${name}: ${e.message}`);
    break; // each test starts from what the one before left
  }
}
report("done");
