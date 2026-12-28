# Malimbe

Everyday tools for [Thunderbird](https://www.thunderbird.net), in one add-on and a matching theme:

- **@Mentions**: type `@` in a message to mention a contact and add them to Cc (or To).
- **Move Conversation To**: right-click a message to move its whole conversation, wherever its messages are.
  Your replies stay in Sent.
- **Readable emails**: one clear font and size for every email you receive. You can turn it off in the settings.
- **Jira links**: issue keys such as `WEB-123` in the emails you read become links to the issue. Off until you fill in
  the settings.
- **Calendars and contacts**: a guide to connect the ones you keep at Infomaniak or IONOS.
- **Theme** (optional): a calm, flat look in greys with one blue accent, light or dark like your system.
- **Assistant** (off by default): the [Claude Code](https://code.claude.com/docs) on your computer can search
  your mail, prepare drafts and propose moves. It can't send, and nothing moves until you click *Move*.

The name comes from the malimbes, African forest birds of the weaver family that build neatly woven nests.

It works on macOS and Linux with Thunderbird 153 (ESR) or newer. Only the assistant needs Claude Code.

## Install

**Without the assistant**: download `malimbe-X.Y.Z.xpi`, and `malimbe-theme-X.Y.Z.xpi` if you want the theme, from the
[latest release](https://github.com/francescopapaleo/malimbe/releases/latest).
In Thunderbird, open *Tools → Add-ons and Themes → ⚙ → Install Add-on From File…*.

**With the assistant**, you also need Claude Code, `zip`, `unzip`, `curl`, and Python 3.9 or newer with SQLite 3.43 or
newer. The installer checks Python.

```bash
git clone https://github.com/francescopapaleo/malimbe.git
cd malimbe
./install.sh
```

Then follow the two steps it prints: add the plugin in Claude Code, and turn on the assistant in the Malimbe
settings.

On Linux, the Snap and Flatpak versions of Thunderbird can block the assistant's helper. Use your distribution's
package or the version from thunderbird.net.

### Theme

Choose it in *Tools → Add-ons and Themes → Themes*. It uses the Open Sans font if it's installed on your computer,
otherwise your system's font. For more room, try *View → Density → Relaxed* and *View → Font Size*.

### Calendars and contacts

In the Malimbe settings, click *Connect…* and choose Infomaniak or IONOS. The page gives you the server address and the
username to copy, and opens the right part of Thunderbird. You type your password in Thunderbird, which does the
syncing: Malimbe never sees it. IONOS describes this for its Mail Business mailboxes.

### Jira links

In the Malimbe settings, enter the address of your Jira (Cloud or your own server, with https) and your project keys,
such as `WEB, OPS`. Only those keys become links, so `UTF-8` stays as it is. Malimbe doesn't sign in to Jira or contact it:
your browser opens the issue when you click.

### Extras

`./install.sh --with NAME...` also sets up these free tools. Other people's are downloaded from their official sources:

- `send-later`: schedule messages.
- `conversations`: Thunderbird Conversations, whole threads in the reading pane.
- `conversations-style`: our clearer look for it.
- `languagetool`: a grammar server on your computer.
- `calendars`: read-only subscriptions to `.ics` links.

`./install.sh --list` describes them, and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) gives their licences.

Thunderbird Conversations shows emails in its own page, which other add-ons can't change. There, readable emails and Jira
links have no effect, and @mentions don't work in the quick reply box. They work in Thunderbird's own windows and tabs.

If Thunderbird says an extra is incompatible, open *Tools → Add-ons and Themes → Extensions*, click
*⚙ → Check for Updates*, then turn it on. If the warning stays after a restart, it doesn't support your version yet.

## Using the assistant

Ask Claude Code in plain words:

- *"What did Maria send me about the venue survey last week?"*
- *"Draft a reply to Maria saying we'll send the report next week."*
- *"Put everything about the Berlin project in one folder."*

Search uses Thunderbird's offline copy, so it only finds folders kept for offline use. The first search builds an
index, which can take a few minutes for a large mailbox. Thunderbird must be open for drafts and moves.

Your own sorting rules can go in `~/.config/malimbe/mail-rules.md`.

## Your privacy

When you ask Claude about your mail, the emails it reads are sent to Anthropic, or to the provider you chose in
Claude Code. Malimbe has no server and collects nothing. Read [PRIVACY.md](PRIVACY.md) before you turn on the
assistant, especially for work email.

## How it works

```
Claude Code ── tbmail.py ──▶ index on your computer ◀── Thunderbird's mail files (read-only)
            └─ tbdraft.py ─▶ private socket ─▶ local helper ─▶ Malimbe add-on ─▶ draft, or proposal to move
```

The add-on uses only Thunderbird's official APIs. It doesn't have the permission to send or permanently delete
mail. Thunderbird asks you separately before the assistant gets the permissions it needs.

The theme is a separate add-on with only colours and a stylesheet. A Thunderbird update can change how parts of it look.

## Update and remove

To update, run `git pull`, then `./install.sh` with Thunderbird closed. `./uninstall.sh` removes the add-on, the theme,
the helper and the mail index. To remove the plugin, run `/plugin uninstall malimbe@malimbe` in Claude Code.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## Licence

Copyright (C) 2026 Francesco Papaleo. [GPL-3.0-or-later](LICENSE). Written with the help of Claude Code.

Malimbe is an independent project. It isn't made, endorsed or sponsored by Mozilla, MZLA Technologies,
Anthropic, Atlassian, Infomaniak or IONOS. Thunderbird, Claude, Claude Code, Jira and the other names are trademarks of
their owners.
