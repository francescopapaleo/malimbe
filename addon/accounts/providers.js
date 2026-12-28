// SPDX-License-Identifier: GPL-3.0-or-later
// Where each provider keeps calendars and contacts, from its own help pages. The only web addresses in the add-on:
// they are shown, copied or opened in the browser when the user clicks. The add-on itself never connects to them.
// Checked on 28 December 2026: the servers answer, and send Thunderbird on to the calendars and contacts.
export const PROVIDERS = [
  {
    id: "infomaniak",
    name: "Infomaniak",
    servers: [{ label: "Infomaniak", address: "https://sync.infomaniak.com" }],
    username: "Your short username, such as AB12345. It isn't your email address: Infomaniak's assistant shows it.",
    password: "With two-step login: an application password, which the assistant offers to create. Without it: your Infomaniak password.",
    link: { label: "Open Infomaniak's Assistant", url: "https://config.infomaniak.com" },
    help: "https://faq.infomaniak.com/2046",
  },
  {
    id: "ionos",
    name: "IONOS",
    note: "IONOS describes this for Mail Business mailboxes. A basic mailbox may not have it.",
    servers: [
      ["IONOS.com", "com"], ["IONOS.ca", "ca"], ["IONOS.co.uk", "co.uk"], ["IONOS.de", "de"], ["IONOS.es", "es"],
      ["IONOS.fr", "fr"], ["IONOS.it", "it"],
    ].map(([label, end]) => ({ label, address: `https://dav.mailbusiness.ionos.${end}` })),
    username: "Your complete email address.",
    usernameIsEmail: true,
    password: "The password of the mailbox.",
    help: "https://www.ionos.com/help/email/managing-mail-business/syncing-mail-business-calendar-with-mac-os-x/",
  },
];
