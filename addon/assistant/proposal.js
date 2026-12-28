// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// The review page of a proposal: the only place where messages are moved, when the user clicks Move.

const $ = (id) => document.getElementById(id);
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const proposalId = Number(new URLSearchParams(location.search).get("id"));
const created = new Map(); // new folder -> id, once created
let rows = [];
let busy = false;

function element(tag, props = {}, ...children) {
  const el = Object.assign(document.createElement(tag), props);
  el.append(...children);
  return el;
}

function makeRow(data, index, result) {
  const counts = new Map();
  for (const m of data.messages) counts.set(m.folder, (counts.get(m.folder) || 0) + 1);
  const from = [...counts].map(([folder, n]) => `${n} in ${folder}`).join(", ");
  const check = element("input", { type: "checkbox", checked: true, ariaLabel: data.title });
  const outcome = element("div", { className: "result" });
  const el = element(
    "div",
    { className: "row" },
    check,
    element("div", { className: "title", textContent: data.title }),
    element("div", { className: "why", textContent: data.why }),
    element(
      "details",
      {},
      element("summary", { textContent: `${plural(data.messages.length, "message")}: ${from}` }),
      element(
        "ul",
        {},
        ...data.messages.map((m) =>
          element("li", {
            textContent: `${new Date(m.date).toLocaleDateString()} · ${m.folder} · ${m.author} · ${m.subject}`,
          })
        )
      )
    ),
    outcome
  );
  check.addEventListener("change", update);
  const row = { data, index, check, el, outcome, done: false };
  if (result !== "waiting") finish(row, result, "Already handled.");
  return row;
}

function finish(row, result, text) {
  row.done = true;
  row.el.classList.add(result === "moved" ? "done" : "failed");
  row.outcome.textContent = text;
}

function update() {
  const open = rows.filter((r) => !r.done);
  const ticked = open.filter((r) => r.check.checked);
  for (const r of rows) r.check.disabled = busy || r.done;
  $("all").disabled = busy || !open.length;
  $("all").checked = open.length > 0 && ticked.length === open.length;
  $("move").disabled = busy || !ticked.length;
  $("move").textContent = ticked.length
    ? `Move ${plural(ticked.reduce((n, r) => n + r.data.messages.length, 0), "Message")}`
    : "Move";
}

async function destination({ id, name, root }) {
  if (id) return id;
  const key = `${root}\n${name}`;
  if (!created.has(key)) created.set(key, (await messenger.folders.create(root, name)).id);
  return created.get(key);
}

async function moveMessages(ids, folderId) {
  try {
    await messenger.messages.move(ids, folderId, { isUserAction: true }); // can be undone
  } catch (e) {
    // Older versions of Thunderbird refuse the option before moving anything.
    if (!/isUserAction|Incorrect argument types/.test(String(e && e.message))) throw e;
    await messenger.messages.move(ids, folderId);
  }
}

async function moveTicked() {
  if (busy) return;
  busy = true;
  update();
  const ticked = rows.filter((r) => !r.done && r.check.checked);
  let moved = 0;
  let failed = 0;
  for (const [i, row] of ticked.entries()) {
    $("status").textContent = `Moving ${i + 1} of ${ticked.length}…`;
    const { to, messages } = row.data;
    let result = "moved";
    try {
      await moveMessages(messages.map((m) => m.id), await destination(to));
      moved += messages.length;
      finish(row, result, `${plural(messages.length, "message")} moved to ${to.name}.`);
    } catch (e) {
      console.error("Malimbe: move", e);
      failed++;
      result = `error, some messages may not have moved: ${e.message}`;
      finish(row, result, `Some messages may not have moved to ${to.name}. (${e.message})`);
    }
    await messenger.runtime.sendMessage({ type: "proposal-result", id: proposalId, row: row.index, result });
  }
  $("status").textContent =
    `${plural(moved, "message")} moved.` + (failed ? ` ${plural(failed, "conversation")} had a problem.` : "");
  busy = false;
  update();
}

async function load() {
  const proposal = await messenger.runtime.sendMessage({ type: "proposal-get", id: proposalId });
  if (!proposal) {
    $("status").textContent = "This proposal is no longer available. Ask your assistant for a new one.";
    return;
  }
  rows = proposal.rows.map((data, i) => makeRow(data, i, proposal.results[i]));
  const groups = new Map(); // destination -> its rows
  for (const row of rows) {
    const { id, name, root } = row.data.to;
    const key = id || `${root}\n${name}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(row);
  }
  for (const group of groups.values()) {
    const { id, name } = group[0].data.to;
    $("list").append(element("h2", { textContent: `To ${name}${id ? "" : " (new folder)"}` }), ...group.map((r) => r.el));
  }
  update();
}

$("all").addEventListener("change", () => {
  for (const r of rows) if (!r.done) r.check.checked = $("all").checked;
  update();
});
$("move").addEventListener("click", moveTicked);
load();
