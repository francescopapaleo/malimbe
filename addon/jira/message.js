// SPDX-License-Identifier: GPL-3.0-or-later
// Runs in the emails you read: turns the keys of your Jira issues, such as WEB-123, into links. Only what is
// displayed changes, not the email. Nothing is sent to Jira until you click a link.
(() => {
  if (window.malimbeJira) return;
  window.malimbeJira = true;
  const OURS = "malimbe-jira";

  async function show() {
    const { jira } = await messenger.storage.local.get("jira");
    for (const link of document.querySelectorAll(`a.${OURS}`)) {
      const parent = link.parentNode;
      link.replaceWith(link.textContent);
      parent.normalize();
    }
    if (!document.body || !jira?.address || !jira.projects.length) return;
    const issue = new RegExp(`(?<![\\p{L}\\p{N}_.-])(?:${jira.projects.join("|")})-[1-9]\\d*(?![\\p{L}\\p{N}_]|[.-]\\d)`, "gu");
    const texts = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const found = [];
    while (texts.nextNode()) {
      const text = texts.currentNode;
      if (text.data.search(issue) >= 0 && !text.parentElement.closest("a, button, select, textarea, script, style")) found.push(text);
    }
    for (const text of found) {
      const parts = [];
      let end = 0;
      for (const { 0: key, index } of text.data.matchAll(issue)) {
        const link = document.createElement("a");
        link.className = OURS;
        link.href = `${jira.address}/browse/${key}`;
        link.title = "Open in Jira";
        link.textContent = key;
        parts.push(text.data.slice(end, index), link);
        end = index + key.length;
      }
      text.replaceWith(...parts, text.data.slice(end));
    }
  }

  messenger.storage.onChanged.addListener((changes) => {
    if (changes.jira) show();
  });
  show();
})();
