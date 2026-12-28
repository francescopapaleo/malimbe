# Privacy policy for the Malimbe add-on

Malimbe has no server. Its authors receive no data, and it has no statistics, ads or tracking.

## Mentions, moving conversations, readable emails, Jira links

These work entirely inside Thunderbird. Mentions reads your address books to suggest contacts. Moving a
conversation reads message headers to find its messages. Jira links look for your project keys in the email
you're reading. Nothing leaves Thunderbird, until you click a Jira link: your browser then opens that issue on the site
you entered in the settings.

## Connecting calendars and contacts

The page behind *Connect…* in the settings shows your email addresses, so that you can copy the right one, and your
provider's server address. Malimbe doesn't contact the provider and never sees your password: you enter it in
Thunderbird, which does the syncing. The provider's own pages open in your browser, only when you click.

## The assistant

It's off until you turn it on in the settings and accept Thunderbird's permission prompt.

**On your computer**
- The add-on exchanges these with a local helper program, through Thunderbird's native messaging: the text,
  subject and recipients of drafts; the identifiers of messages to reply to, forward or move; and the result.
- The helper's log records the time, the command and any error message, which can contain a message identifier or
  a folder name.
- The search tool reads Thunderbird's offline mail files without changing them, and keeps its own index, which
  contains the text of your emails. The index is on your computer:
  `~/Library/Caches/malimbe` (macOS) or `~/.cache/malimbe` (Linux). `./uninstall.sh` deletes it.

**Sent to a third party**
- Claude Code sends what it reads to answer you to Anthropic, or to the provider you set up in Claude Code. This can
  include email text, names, addresses, subjects, and attachments you ask about.
- It uses your own account. That provider's terms and privacy policy apply, including on how long data is kept and
  whether it's used for training. See
  [Claude Code's data usage page](https://code.claude.com/docs/en/data-usage).

Emails contain other people's personal data. If you use a work account, check that your organisation allows this.

**Turning it off**: the switch in the settings disconnects the add-on and gives the permissions back. The search tool
is part of the Claude Code plugin, so remove the plugin too if you want Claude Code to stop reading your mail.

## Extras

Each extra is a separate program with its own policy. The installer downloads them from their official sites, which
see your IP address as with any download.
