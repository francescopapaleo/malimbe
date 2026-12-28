// SPDX-License-Identifier: GPL-3.0-or-later
import assert from "node:assert/strict";
import { test } from "node:test";
import { fake, folder, load, mail } from "./fake.mjs";

const inbox = folder("Inbox", { use: ["inbox"] });
const sent = folder("Sent", { use: ["sent"] });
const trash = folder("Trash", { use: ["trash"] });
const acme = folder("Acme");
const shows = folder("Shows");
const other = folder("Inbox", { account: "b", use: ["inbox"] });
const folders = [inbox, sent, trash, acme, shows, other];

async function found(messages, ...selected) {
  fake({ folders, messages });
  const { findConversation } = await load("background/conversation.js");
  const result = await findConversation(selected.map((mid) => messages.find((m) => m.headerMessageId === mid)));
  return result.map((m) => m.headerMessageId).sort();
}

test("follows replies through every folder, from any message", async () => {
  const messages = [
    mail(inbox, "1", "Quote"), mail(sent, "2", "Re: Quote", ["1"]), mail(shows, "3", "RE: Re: Quote", ["1", "2"]),
    mail(inbox, "4", "Fwd: Quote", ["3"]),
  ];
  for (const m of messages) assert.deepEqual(await found(messages, m.headerMessageId), ["1", "2", "3", "4"]);
});

test("the same subject without a reply link is another conversation", async () => {
  const messages = [mail(inbox, "1", "Invoice"), mail(inbox, "2", "Invoice"), mail(inbox, "3", "Re: Invoice", ["2"])];
  assert.deepEqual(await found(messages, "1"), ["1"]);
  assert.deepEqual(await found(messages, "2"), ["2", "3"]);
});

test("finds earlier messages whose subject was different", async () => {
  const messages = [mail(inbox, "1", "Hello"), mail(inbox, "2", "New plan (was: Hello)", ["1"])];
  assert.deepEqual(await found(messages, "2"), ["1", "2"]);
});

test("understands French, German and Italian reply prefixes", async () => {
  const messages = [mail(inbox, "1", "Devis"), mail(inbox, "2", "TR : Rép : Devis", ["1"]), mail(inbox, "3", "AW: R: Devis", ["1"])];
  assert.deepEqual(await found(messages, "1"), ["1", "2", "3"]);
});

test("leaves Trash and other accounts alone, unless selected", async () => {
  const messages = [mail(inbox, "1", "Plan"), mail(trash, "2", "Re: Plan", ["1"]), mail(other, "3", "Re: Plan", ["1"])];
  assert.deepEqual(await found(messages, "1"), ["1"]);
  assert.deepEqual(await found(messages, "2"), ["1", "2"]);
});

test("messages without a subject don't pull in the others", async () => {
  const messages = [mail(inbox, "1", ""), mail(inbox, "2", ""), mail(inbox, "3", "Re:", ["1"])];
  assert.deepEqual(await found(messages, "1"), ["1"]);
});

test("moves what isn't in Sent or already there, in one step that can be undone", async () => {
  const messages = [mail(inbox, "1", "Quote"), mail(sent, "2", "Re: Quote", ["1"]), mail(acme, "3", "Re: Quote", ["1"])];
  const { calls } = fake({ folders, messages });
  const { moveConversation } = await load("background/conversation.js");
  assert.equal(await moveConversation([messages[1]], acme.id), 1);
  assert.deepEqual(calls.moves, [{ ids: [messages[0].id], to: acme.id, options: { isUserAction: true } }]);
  assert.equal(messages[1].folder, sent);
  assert.equal(await moveConversation([messages[0]], acme.id), 0);
  assert.equal(calls.moves.length, 1, "nothing left to move");
});

test("a failed move is reported, not swallowed", async () => {
  const messages = [mail(inbox, "1", "Quote")];
  const { messenger } = fake({ folders, messages });
  messenger.messages.move = async () => { throw new Error("offline"); };
  const { moveConversation } = await load("background/conversation.js");
  await assert.rejects(moveConversation(messages, acme.id), /offline/);
});

const settle = () => new Promise((r) => setTimeout(r, 400));

test("the menu lists folders, moves on click and remembers the folder", async () => {
  const child = folder("R&D");
  const parent = folder("Clients", { sub: [child] });
  const unified = folder("All", { isVirtual: true });
  const messages = [mail(inbox, "1", "Quote"), mail(inbox, "2", "Re: Quote", ["1"]), mail(inbox, "3", "Lunch")];
  const f = fake({ folders: [inbox, parent, unified], messages });
  const { setMoveMenu } = await load("background/move-menu.js");
  setMoveMenu(true);
  await settle();
  const titles = () => f.calls.menus.map((m) => m.title);
  assert.ok(titles().includes("R&&D"), "& is escaped in menus");
  assert.ok(!titles().includes("All"), "unified folders can't receive messages");
  assert.equal(new Set(f.calls.menus.map((m) => m.id)).size, f.calls.menus.length, "ids are unique");

  const [click] = f.messenger.menus.onClicked.listeners;
  await click({ menuItemId: `to:${child.id}`, selectedMessages: { id: null, messages: [messages[1], messages[2]] } });
  assert.deepEqual(messages.map((m) => m.folder.name), ["R&D", "R&D", "R&D"], "both selected conversations moved");
  assert.deepEqual(f.calls.notes, ["3 messages moved to R&D."]);
  assert.deepEqual(f.stored.recent, [child.id]);
  await settle();
  assert.ok(f.calls.menus.some((m) => m.id === `recent:${child.id}`));

  setMoveMenu(false);
  await settle();
  assert.deepEqual(f.calls.menus, [], "nothing left when turned off");
});

test("clicking a parent folder's label moves nothing", async () => {
  const f = fake({ folders, messages: [mail(inbox, "1", "Quote")] });
  await load("background/move-menu.js");
  const [click] = f.messenger.menus.onClicked.listeners;
  await click({ menuItemId: "in:a/Acme", selectedMessages: { id: null, messages: f.messages } });
  assert.deepEqual(f.calls.moves, []);
});
