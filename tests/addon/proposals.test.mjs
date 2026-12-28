// SPDX-License-Identifier: GPL-3.0-or-later
import assert from "node:assert/strict";
import { test } from "node:test";
import { fake, folder, load, mail, send } from "./fake.mjs";

const inbox = folder("Inbox", { use: ["inbox"] });
const sent = folder("Sent", { use: ["sent"] });
const acme = folder("Acme", { path: "/Clients/Acme" });
const acme2 = folder("Acme", { id: "a/Old/Acme", path: "/Old/Acme" });
const shows = folder("Shows");
const PAGE = { url: "moz-extension://malimbe/assistant/proposal.html?id=1" };

async function start(folders = [inbox, sent, acme, shows]) {
  const messages = [mail(inbox, "1", "Quote"), mail(sent, "2", "Re: Quote", ["1"]), mail(shows, "3", "Travel")];
  const f = fake({ folders, messages });
  return { ...f, ...(await load("background/moves.js")) };
}

test("a proposal opens a page and moves nothing", async () => {
  const f = await start();
  const summary = await f.proposeMoves({ moves: [{ to: "clients/acme", message_ids: ["1", "2", "9"] }] });
  assert.equal(summary.messages, 1);
  assert.equal(summary.left_in_sent_trash_or_drafts, 1);
  assert.equal(summary.not_found, 1);
  assert.equal(summary.waiting_for_approval, true);
  assert.deepEqual(f.calls.moves, []);
  assert.equal(f.calls.tabs.length, 1);
  assert.equal(f.movesStatus().conversations[0].result, "waiting");
});

test("only the proposal page can read a proposal or report a result", async () => {
  const f = await start();
  await f.proposeMoves({ moves: [{ to: "Acme", message_ids: ["1"] }] });
  assert.equal(send(f, { type: "proposal-get", id: 1 }, { url: "https://evil.example/assistant/proposal.html" }), undefined);
  send(f, { type: "proposal-result", id: 1, row: 0, result: "moved" }, { url: "moz-extension://other/" });
  assert.equal(f.movesStatus().conversations[0].result, "waiting");
  assert.equal((await send(f, { type: "proposal-get", id: 1 }, PAGE)).rows.length, 1);
  send(f, { type: "proposal-result", id: 1, row: 0, result: "moved" }, PAGE);
  assert.equal(f.movesStatus().conversations[0].result, "moved");
});

test("bad proposals are refused", async () => {
  const f = await start([inbox, sent, acme, acme2]);
  const refuse = (moves, why) => assert.rejects(f.proposeMoves({ moves }), why);
  await refuse([], /required/);
  await refuse([{ to: "Acme" }], /message_ids/);
  await refuse([{ to: "Shows", message_ids: ["1", "1"] }], /listed twice/);
  await refuse([{ to: "Acme", message_ids: ["1"] }], /Several folders/);
  await refuse([{ to: "Sent", message_ids: ["1"] }], /can't be moved/);
  await refuse([{ to: "New/Folder", message_ids: ["1"] }], /top level/);
  assert.deepEqual(f.calls.tabs, []);
});

test("new folders are announced, and messages already there are left out", async () => {
  const f = await start();
  assert.deepEqual((await f.proposeMoves({ moves: [{ to: "Fairs", message_ids: ["1"] }] })).new_folders, ["Fairs"]);
  const same = await f.proposeMoves({ moves: [{ to: "Shows", message_ids: ["3"] }] });
  assert.equal(same.already_there, 1);
  assert.equal(same.waiting_for_approval, false);
});
