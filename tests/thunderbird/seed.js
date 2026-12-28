// SPDX-License-Identifier: GPL-3.0-or-later
// Runs inside a copy of the add-on and fills the throwaway profile with invented mail and a contact. Started by
// run.py, never packaged.
const report = (line) => window.dump(`MALIMBE-TEST ${line}\n`);

async function until(what, check) {
  for (let i = 0; i < 200; i++) {
    const value = await check();
    if (value) return value;
    await new Promise((r) => setTimeout(r, 50));
  }
  throw new Error(`Waited too long: ${what}`);
}

const MAIL = [
  // folder, id, subject, the message it answers, body
  ["inbox", "quote-1", "Quote for the hall", "", "Hello"],
  ["sent", "quote-2", "Re: Quote for the hall", "quote-1", "Thanks"],
  ["inbox", "quote-3", "Re: Quote for the hall", "quote-2", "You're welcome"],
  ["inbox", "other", "Quote for the hall", "", "Same subject, another conversation"],
  ["inbox", "fair", "Travel to the fair", "", "Train at nine"],
  ["inbox", "html", "Newsletter", "", '<p id="text" style="font: 31px serif">Big letters</p>'],
  ["inbox", "jira", "Issues", "", `<p id="yes">WEB-12, (OPS-3) and WEB-7/WEB-8. <i>WEB-10</i></p>
    <p id="no">UTF-8 COVID-19 ABC-1 web-5 WEB-0 WEB-012 XWEB-1 WEB-12x WEB-1.5 WEB-1-2 my-WEB-1 \u00c9WEB-1 WEB- 5</p>
    <a id="own" href="https://acme.example/">WEB-99</a>`],
  ["inbox", "jira-text", "Plain issues", "", "Please see WEB-21.\r\n> quoted OPS-4"],
];

try {
  const account = await until("the account", async () => (await messenger.accounts.list(true)).find((a) => a.type === "pop3"));
  const folder = (use) => until(use, async () =>
    (await messenger.folders.getSubFolders(account.rootFolder.id, true)).find((f) => f.specialUse.includes(use)));
  for (const [use, id, subject, answers, body] of MAIL) {
    const text = [
      `Message-ID: <${id}@test.example>`, "Date: Mon, 02 Mar 2026 10:00:00 +0000", "From: Ann <ann@acme.example>",
      "To: me@example.com", `Subject: ${subject}`, ...(answers ? [`References: <${answers}@test.example>`] : []),
      `Content-Type: text/${body.startsWith("<") ? "html" : "plain"}; charset=utf-8`, "", body, "",
    ].join("\r\n");
    const file = new File([text], `${id}.eml`, { type: "message/rfc822" });
    await messenger.messages.import(file, (await folder(use)).id);
  }
  await messenger.folders.create(account.rootFolder.id, "Acme");
  const book = await messenger.addressBooks.create({ name: "Test" });
  await messenger.contacts.create(book, null, { DisplayName: "José Pérez", PrimaryEmail: "jose@acme.example" });
  report("ready");
} catch (e) {
  report(`failed: ${e.message}`);
}
