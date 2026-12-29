# Publishing on addons.thunderbird.net

How Malimbe follows the rules of Thunderbird's add-on store, and what to send with a submission. Sources, read on
28 December 2026: the [review policy](https://thunderbird.github.io/atn-review-policy/) and the
[reviewer guide](https://addons-reviewer-guide.thunderbird.net/add-on-review-guide). Read them again before submitting.

Status: 0.1.0 came out on GitHub on 29 December 2026, and isn't in the store yet. It is being used with real mail first.

`tests/test_store.py` checks what can be checked on the packaged files, every time `scripts/check.sh` runs.

## The rules, for every change

| Rule | In Malimbe |
|---|---|
| Ask only for permissions that are used now, not for later | Each one is explained below, and the test finds where it's used |
| No remote code, `eval`, or HTML made from text | Build pages with `createElement` and `textContent`. The add-on makes no network requests |
| Readable code: nothing minified or generated | The `.xpi` holds the files of `addon/` as they are. There's no build step to reproduce |
| No unused or duplicate files | The test follows what each file loads, from `manifest.json` |
| No Experiment where an official API exists | The main add-on has none |
| Sharing data needs the user's consent first | Nothing is shared: no network requests, no other program |
| No "Thunderbird" or "Mozilla" in the name, except "… for Thunderbird" | "Malimbe" and "Malimbe Theme" |
| Works for everyone, not just one team | Yes |
| No external links in the description | Use the homepage and support fields |

## Why each permission

| Permission | Used for |
|---|---|
| `accountsRead`, `messagesRead` | Find the messages of a conversation, by their headers |
| `messagesMove` | Move them, when the user picks a folder |
| `addressBooks` | Suggest contacts after `@` |
| `compose` | Show the suggestions while writing, add the person to Cc or To |
| `menus` | *Move Conversation To* |
| `notifications` | Say what was moved |
| `storage` | Settings and recent folders |
| `messagesModify` | Readable emails: a stylesheet for received messages. It changes how they look, not the messages |

## What to submit

Malimbe reads messages and contacts, so a person reviews it. Answer reviewers within 10 days.

1. Run `scripts/check.sh` and `tests/thunderbird/run.py`.
2. Build with `./scripts/build.sh`, or take the files of the GitHub release.
3. Paste the whole of [PRIVACY.md](PRIVACY.md) in the privacy policy field. A link isn't accepted.
4. Add screenshots with invented names, and the description and notes below.

**Description**

> Everyday tools for your mail:
>
> - @Mentions: type @ and a name in a message to mention a contact and add them to Cc, or To if you prefer.
> - Move Conversation To: right-click a message to move its whole conversation. Your replies stay in Sent.
> - Readable emails: one clear font and size for the emails you receive. You can turn it off in the settings.
>
> Privacy: everything works inside Thunderbird. Nothing is sent anywhere.

**Notes to reviewers**

> No account is needed to test it.
>
> 1. Mentions: add a contact, write a message, type @ and the first letters of the name, press Enter. The person is added
>    to Cc. Delete the mention: they're removed.
> 2. Move Conversation To: right-click a message that has replies, and pick a folder. Undo works.
> 3. Readable emails: open an HTML message, then turn the feature off in the add-on's settings and open it again.
>
> The source is the package itself: nothing is minified or generated, and there are no third-party libraries.

## Open questions before the first submission

- **The theme** uses a `theme_experiment` stylesheet. The policy doesn't mention these; it says add-ons with
  Experiments are reviewed by hand. Ask the reviewers first, or publish the theme on GitHub only.
- **Icon and screenshots**: the current icon is a plain outline.
