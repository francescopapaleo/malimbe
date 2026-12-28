# Publishing on addons.thunderbird.net

How Malimbe follows the rules of Thunderbird's add-on store, and what to send with a submission. Sources, read on
28 December 2026: the [review policy](https://thunderbird.github.io/atn-review-policy/) and the
[reviewer guide](https://addons-reviewer-guide.thunderbird.net/add-on-review-guide). Read them again before submitting.

`tests/test_store.py` checks what can be checked on the packaged files, every time `scripts/check.sh` runs.

## The rules, for every change

| Rule | In Malimbe |
|---|---|
| Ask only for permissions that are used now, not for later | Each one is explained below, and the test finds where it's used |
| No remote code, `eval`, or HTML made from text | Build pages with `createElement` and `textContent`. The add-on makes no network requests: the web addresses in `accounts/providers.js` are only shown, copied, or opened in the browser on a click |
| Readable code: nothing minified or generated | The `.xpi` holds the files of `addon/` as they are. There's no build step to reproduce |
| No unused or duplicate files | The test follows what each file loads, from `manifest.json` |
| No Experiment where an official API exists | The main add-on has none |
| No surprises: anything that shares data is off by default | The assistant needs the switch, the consent text and Thunderbird's own prompt |
| Consent says what is shared, and can be refused and withdrawn | In the settings: *Cancel*, and the same switch to turn it off |
| If an update shares more data, ask everyone for consent again | Turn the assistant off on such an update, and say why |
| Native messaging is described in the privacy policy | [PRIVACY.md](PRIVACY.md) lists what goes to the helper |
| No "Thunderbird" or "Mozilla" in the name, except "… for Thunderbird" | "Malimbe" and "Malimbe Theme" |
| Works for everyone, not just one team | Yes. The assistant needs Claude Code, which anyone can get |
| No external links in the description | Use the homepage and support fields |

## Why each permission

| Permission | Used for |
|---|---|
| `accountsRead`, `messagesRead` | Find the messages of a conversation, by their headers |
| `messagesMove` | Move them, when the user picks a folder or approves a proposal |
| `accountsFolders` | Create a new folder that the user approved in a proposal |
| `addressBooks` | Suggest contacts after `@` |
| `compose` | Show the suggestions while writing, add the person to Cc or To, open drafts |
| `compose.save` | Save the assistant's drafts. There's no permission to send |
| `menus` | *Move Conversation To* |
| `notifications` | Say what was moved |
| `storage` | Settings and recent folders |
| `messagesModify` | Readable emails: a stylesheet for received messages. Jira links: a script that turns issue keys into links. Both change what is displayed, not the messages |
| `nativeMessaging` (optional) | The assistant: talk to the helper on the same computer |
| `sensitiveDataUpload` (optional) | The assistant: tell the user that mail can reach a third party |

## What to submit

Malimbe reads messages and contacts, so a person reviews it. Answer reviewers within 10 days.

1. Run `scripts/check.sh` and `tests/thunderbird/run.py`.
2. Build with `NO_CHAT=1 ./scripts/build.sh`, or take the files of the GitHub release. Never submit a build that
   includes the chat.
3. Paste the whole of [PRIVACY.md](PRIVACY.md) in the privacy policy field. A link isn't accepted.
4. Add screenshots with invented names, and the description and notes below.

**Description**

> Everyday tools for your mail:
>
> - @Mentions: type @ and a name in a message to mention a contact and add them to Cc, or To if you prefer.
> - Move Conversation To: right-click a message to move its whole conversation. Your replies stay in Sent.
> - Readable emails: one clear font and size for the emails you receive. You can turn it off in the settings.
> - Jira links: issue keys such as WEB-123 in the emails you read open the issue in your browser. Off until you enter
>   the address of your Jira and your project keys.
> - Calendars and contacts: a guide to connect the ones you keep at Infomaniak or IONOS.
> - Assistant (off by default): lets the Claude Code installed on your computer prepare drafts and propose moves. It
>   needs a helper program, installed separately. It can't send mail, and nothing moves until you click Move.
>
> Privacy: the first five work entirely inside Thunderbird, which syncs your calendars and contacts itself. If you turn on the assistant, the add-on exchanges the
> text and recipients of drafts, and lists of messages to move, with the helper on your computer. The emails Claude Code
> reads for you are sent to Anthropic, or to the provider you chose there.

**Notes to reviewers**

> No account is needed to test the first five features.
>
> 1. Mentions: add a contact, write a message, type @ and the first letters of the name, press Enter. The person is added
>    to Cc. Delete the mention: they're removed.
> 2. Move Conversation To: right-click a message that has replies, and pick a folder. Undo works.
> 3. Readable emails: open an HTML message, then turn the feature off in the add-on's settings and open it again.
> 4. Jira links: in the settings, enter acme.atlassian.net and WEB. In an email with the text WEB-123, the key becomes
>    a link.
> 5. Calendars and contacts: click Connect in the settings. The page only shows addresses to copy, and opens the
>    calendar, the address book, or the provider's page in the browser.
> 6. Assistant: needs the helper from the homepage, on macOS or Linux, best in a virtual machine. Without Claude Code,
>    `plugin/skills/thunderbird-mail/tbdraft.py new --to a@b.example --subject Test --body Hello` opens a draft.
>
> The source is the package itself: nothing is minified or generated, and there are no third-party libraries.

## Open questions before the first submission

- **The theme** uses a `theme_experiment` stylesheet. The policy doesn't mention these; it says add-ons with
  Experiments are reviewed by hand. Ask the reviewers first, or publish the theme on GitHub only.
- **The helper** is installed outside the store. Its description has to stay clear that it's optional and separate.
- **Icon and screenshots**: the current icon is a plain outline.
