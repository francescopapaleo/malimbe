// SPDX-License-Identifier: GPL-3.0-or-later
import assert from "node:assert/strict";
import { test } from "node:test";
import { fake, load, send } from "./fake.mjs";

const TAB = 7;
const from = { tab: { id: TAB } };
const contacts = [
  { properties: { DisplayName: "José Pérez", PrimaryEmail: "jose@acme.example", SecondEmail: "jp@home.example" } },
  { properties: { DisplayName: "Ann Jose", PrimaryEmail: "ann@acme.example" } },
  { vCard: "BEGIN:VCARD\r\nFN:Bob Stone\\, Jr\r\nEMAIL;TYPE=work:bob@acme.exa\r\n mple\r\nEND:VCARD" },
];

async function start({ stored = {}, details = {} } = {}) {
  const f = fake({ contacts, stored });
  f.windows.set(TAB, { to: [], cc: [], bcc: [], ...details });
  await load("background/mentions.js");
  return {
    ...f,
    recipients: () => f.windows.get(TAB),
    search: (query) => send(f, { type: "search", query }),
    add: (name, email) => send(f, { type: "add", name, email }, from),
    sync: (...emails) => send(f, { type: "sync", emails }, from),
  };
}

test("search ignores accents and case, and puts names that start with it first", async () => {
  const { search } = await start();
  assert.deepEqual((await search("JOSE")).map((c) => c.email), ["jose@acme.example", "jp@home.example", "ann@acme.example"]);
  assert.deepEqual((await search("pérez jo")).map((c) => c.email), ["jose@acme.example", "jp@home.example"]);
  assert.deepEqual(await search("bob"), [{ name: "Bob Stone, Jr", email: "bob@acme.example" }], "folded vCard lines");
  assert.deepEqual(await search("  "), []);
});

test("a mention adds to Cc, or To if chosen", async () => {
  const cc = await start();
  await cc.add("Ann Jose", "ann@acme.example");
  assert.deepEqual(cc.recipients().cc, ['"Ann Jose" <ann@acme.example>']);
  const to = await start({ stored: { field: "to" } });
  await to.add('Ann "AJ" Jose', "ann@acme.example");
  assert.deepEqual(to.recipients().to, ['"Ann AJ Jose" <ann@acme.example>'], "quotes can't break the address");
});

test("someone already on the message isn't added twice, or removed with the mention", async () => {
  const { add, sync, recipients } = await start({ details: { cc: ["Ann <ANN@acme.example>"] } });
  await add("Ann Jose", "ann@acme.example");
  assert.deepEqual(recipients().cc, ["Ann <ANN@acme.example>"]);
  await sync();
  assert.deepEqual(recipients().cc, ["Ann <ANN@acme.example>"]);
});

test("deleting the mention removes the person, and undo brings them back", async () => {
  const { add, sync, recipients } = await start({ details: { cc: ["Zoe <zoe@acme.example>"] } });
  await add("Ann Jose", "ann@acme.example");
  await sync();
  assert.deepEqual(recipients().cc, ["Zoe <zoe@acme.example>"], "people added by hand stay");
  await sync("ann@acme.example");
  assert.deepEqual(recipients().cc, ["Zoe <zoe@acme.example>", '"Ann Jose" <ann@acme.example>']);
});

test("two mentions at once are both added", async () => {
  const { add, recipients } = await start();
  await Promise.all([add("Ann", "ann@acme.example"), add("Bob", "bob@acme.example")]);
  assert.equal(recipients().cc.length, 2);
});
