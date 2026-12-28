// SPDX-License-Identifier: GPL-3.0-or-later
"use strict";
// Runs inside the message editor document of every compose window.

(() => {
  const POPUP_ID = "tbm-mention-popup";
  // "@" at start of line or after whitespace/opening punctuation, then up to two words
  const TRIGGER = /(?:^|[\s(\[{"'«])@([\p{L}\p{N}._'-]+(?: [\p{L}\p{N}._'-]*)?)$/u;

  let state = null; // { node, start, end, query, items, index }
  let seq = 0;
  let timer = null;

  function popup() {
    return document.getElementById(POPUP_ID);
  }

  function close() {
    const p = popup();
    if (p) p.remove();
    state = null;
  }

  function caretContext() {
    const sel = window.getSelection();
    if (!sel || !sel.isCollapsed || !sel.rangeCount) return null;
    const node = sel.anchorNode;
    if (!node || node.nodeType !== Node.TEXT_NODE) return null;
    if (node.parentElement && node.parentElement.closest(".tbm-mention, a, blockquote[type=cite]")) return null;
    const before = node.data.slice(0, sel.anchorOffset);
    const m = before.match(TRIGGER);
    if (!m) return null;
    const query = m[1];
    return { node, start: sel.anchorOffset - query.length - 1, end: sel.anchorOffset, query };
  }

  function render() {
    let p = popup();
    if (!state || !state.items.length) {
      if (p) p.remove();
      return;
    }
    if (!p) {
      p = document.createElement("div");
      p.id = POPUP_ID;
      p.setAttribute("contenteditable", "false");
      // outside <body>: never part of the editable message
      document.documentElement.appendChild(p);
    }
    p.textContent = "";
    state.items.forEach((c, i) => {
      const row = document.createElement("div");
      row.className = "tbm-row" + (i === state.index ? " tbm-active" : "");
      const n = document.createElement("span");
      n.className = "tbm-name";
      n.textContent = c.name;
      const e = document.createElement("span");
      e.className = "tbm-email";
      e.textContent = c.email;
      row.append(n, e);
      row.addEventListener("mousedown", (ev) => {
        ev.preventDefault();
        state.index = i;
        choose();
      });
      p.appendChild(row);
    });
    const r = document.createRange();
    r.setStart(state.node, state.start);
    r.setEnd(state.node, state.end);
    const rect = r.getBoundingClientRect();
    const below = rect.bottom + 4;
    const h = p.offsetHeight;
    const top = below + h > window.innerHeight && rect.top - h - 4 > 0 ? rect.top - h - 4 : below;
    p.style.top = `${top + window.scrollY}px`;
    p.style.left = `${Math.max(4, Math.min(rect.left, window.innerWidth - p.offsetWidth - 8)) + window.scrollX}px`;
  }

  async function update() {
    const ctx = caretContext();
    if (!ctx) return close();
    const my = ++seq;
    const items = await browser.runtime.sendMessage({ type: "search", query: ctx.query });
    if (my !== seq) return; // a newer keystroke won
    const again = caretContext();
    if (!again || again.query !== ctx.query) return;
    state = { ...again, items: items || [], index: 0 };
    render();
  }

  function insertMention(c) {
    const { node, start, end } = state;
    const range = document.createRange();
    range.setStart(node, start);
    range.setEnd(node, end);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);

    const a = document.createElement("a");
    a.className = "tbm-mention";
    a.href = "mailto:" + c.email;
    a.style.cssText = "color:#0b5cad;text-decoration:none;font-weight:600;";
    a.textContent = "@" + c.name;
    const html = a.outerHTML + "&nbsp;";

    let ok = false;
    try {
      ok = document.execCommand("insertHTML", false, html);
    } catch (e) {
      ok = false;
    }
    if (!ok) {
      // plain-text editor or execCommand unavailable: fall back to direct DOM edit
      range.deleteContents();
      const isPlain = !document.body || document.body.style.whiteSpace === "pre-wrap" ||
        document.querySelector("body > pre, body[style*='pre']");
      const nodeToInsert = isPlain ? document.createTextNode("@" + c.name) : a;
      const space = document.createTextNode(" ");
      range.insertNode(space);
      range.insertNode(nodeToInsert);
      const after = document.createRange();
      after.setStartAfter(space);
      after.collapse(true);
      sel.removeAllRanges();
      sel.addRange(after);
    }
  }

  async function choose() {
    if (!state || !state.items.length) return;
    const c = state.items[state.index];
    insertMention(c);
    close();
    lastSent = null; // a new recipient: report the mentions again, even if this one is deleted at once
    scheduleSync();
    try {
      await browser.runtime.sendMessage({ type: "add", name: c.name, email: c.email });
    } catch (e) {
      console.error("Mentions: could not add recipient", e);
    }
  }

  document.addEventListener(
    "keydown",
    (ev) => {
      if (!state || !popup()) return;
      const n = state.items.length;
      let handled = true;
      if (ev.key === "ArrowDown") state.index = (state.index + 1) % n;
      else if (ev.key === "ArrowUp") state.index = (state.index - 1 + n) % n;
      else if (ev.key === "Enter" || ev.key === "Tab") choose();
      else if (ev.key === "Escape") close();
      else handled = false;
      if (handled) {
        ev.preventDefault();
        ev.stopPropagation();
        if (state) render();
      }
    },
    true
  );

  // ---- keep recipients in step with the mentions in the body ----
  let syncTimer = null;
  let lastSent = "";

  function mentionEmails() {
    const out = new Set();
    for (const a of document.querySelectorAll("a.tbm-mention[href^='mailto:']")) {
      if (a.closest("blockquote[type=cite]")) continue; // quoted from someone else's message
      if (!a.textContent.trim()) continue;
      out.add(decodeURIComponent(a.getAttribute("href").slice(7)).split("?")[0].toLowerCase());
    }
    return [...out].sort();
  }

  function scheduleSync() {
    clearTimeout(syncTimer);
    syncTimer = setTimeout(() => {
      const emails = mentionEmails();
      const key = emails.join(",");
      if (key === lastSent) return;
      lastSent = key;
      browser.runtime.sendMessage({ type: "sync", emails }).catch(() => {});
    }, 300);
  }

  document.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(update, 80);
    scheduleSync();
  });
  document.addEventListener("mousedown", (ev) => {
    if (!ev.target.closest || !ev.target.closest("#" + POPUP_ID)) close();
  });
  window.addEventListener("blur", close);
  window.addEventListener("scroll", () => state && render(), { passive: true });

  browser.runtime.onMessage.addListener((msg) => {
    if (msg.type === "cleanup") {
      close();
      return Promise.resolve(true);
    }
    return false;
  });
})();
