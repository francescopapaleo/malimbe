# Security

## Reporting a problem

Please don't open a public issue. Use *Security → Report a vulnerability* on the project's GitHub page.
Use invented emails in your report, never real ones.

## What Malimbe protects against

Emails can contain text written to manipulate an AI assistant. So the limits don't depend on the assistant behaving:

- The add-on doesn't have the permission to send mail, and has no command for it.
- Moves only happen from the proposal page, when the user clicks *Move*. No command approves a proposal.
- The assistant's permissions are optional, and off until the user turns them on.
- Only programs running as the user can reach the helper, through a socket with owner-only access.

`tests/test_safety.py` checks several of these on every change.

## What it can't protect against

- In Claude Code, the assistant also has the tools and permissions you gave Claude Code, such as running commands.
  Keep its permission prompts on when it works with mail.
- A malicious email could still influence what a draft says. Read drafts before you send them.
- Another program running under your account can read Thunderbird's mail files directly, with or without Malimbe.
