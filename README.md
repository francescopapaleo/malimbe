# Malimbe

Everyday tools for [Thunderbird](https://www.thunderbird.net), in one add-on and a matching theme:

- **@Mentions**: type `@` in a message to mention a contact and add them to Cc (or To).
- **Move Conversation To**: right-click a message to move its whole conversation, wherever its messages are.
  Your replies stay in Sent.
- **Readable emails**: one clear font and size for every email you receive. You can turn it off in the settings.
- **Theme** (optional): a calm, flat look in greys with one blue accent, light or dark like your system.

The name comes from the malimbes, African forest birds of the weaver family that build neatly woven nests.

It works on macOS and Linux with Thunderbird 153 (ESR) or newer.

## Install

Download `malimbe-X.Y.Z.xpi`, and `malimbe-theme-X.Y.Z.xpi` if you want the theme, from the
[latest release](https://github.com/francescopapaleo/malimbe/releases/latest).
In Thunderbird, open *Tools → Add-ons and Themes → ⚙ → Install Add-on From File…*.

**With the extras**, use the installer instead. It needs `zip`, `unzip` and `curl`:

```bash
git clone https://github.com/francescopapaleo/malimbe.git
cd malimbe
./install.sh
```

### Theme

Choose it in *Tools → Add-ons and Themes → Themes*. It uses the Open Sans font if it's installed on your computer,
otherwise your system's font. For larger text and more room, add the `reading-defaults` extra, or use *View → Font Size* and *View → Density → Relaxed*.

### Extras

`./install.sh --with NAME...` also sets up these free tools. Other people's are downloaded from their official sources:

- `send-later`: schedule messages.
- `conversations`: Thunderbird Conversations, whole threads in the reading pane.
- `conversations-style`: our clearer look for it, with readable emails.
- `languagetool`: a grammar server on your computer.
- `reading-defaults`: larger text, more spacing, names without addresses, newest messages first.
- `calendars`: read-only subscriptions to `.ics` links.

`./install.sh --list` describes them, and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) gives their licences.

Thunderbird Conversations shows emails in its own page, which other add-ons can't change. So:

- **Readable emails** needs the `conversations-style` extra there. While it's installed, received emails are readable
  everywhere, even if you turn the feature off in the settings.
- **@Mentions** don't work in the quick reply box. To mention people when you reply, tick *Hide Quick Reply* in the
  preferences of Conversations: its reply arrows open Thunderbird's own message window.

If Thunderbird says an extra is incompatible, open *Tools → Add-ons and Themes → Extensions*, click
*⚙ → Check for Updates*, then turn it on. If the warning stays after a restart, it doesn't support your version yet.

## Your privacy

Everything happens inside Thunderbird. Malimbe has no server, makes no network requests and collects nothing. See
[PRIVACY.md](PRIVACY.md).

The add-on uses only Thunderbird's official APIs. It doesn't have the permission to send or permanently delete mail.

The theme is a separate add-on with only colours and a stylesheet. A Thunderbird update can change how parts of it look.

## Update and remove

To update, run `git pull`, then `./install.sh` with Thunderbird closed. `./uninstall.sh` removes the add-on and
the theme, and `./uninstall.sh --extras NAME...` an extra.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a security problem, see [SECURITY.md](SECURITY.md).

## Licence

Copyright (C) 2026 Francesco Papaleo. [GPL-3.0-or-later](LICENSE). Written with the help of Claude Code.

Malimbe is an independent project. It isn't made, endorsed or sponsored by Mozilla or MZLA
Technologies. Thunderbird is a trademark of its owner.
