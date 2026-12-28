---
tags: [sort-mail]
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

Help me sort my Thunderbird mail. My `mail-rules.md` says:

- Everything with Tessaly (tessaly.example) goes in "Suppliers".
- Our own domains: ourfirm.example, ourlab.example.

This is what `conversations.py splits` shows:

[301] Amplifier delivery   (2026-01-12 to 2026-02-02)
      11 in Norvik, 3 in Inbox
      outside: tessaly.example (12), ourlab.example (6)
[302] Norvik training week   (2026-03-01 to 2026-03-15)
      9 in Norvik, 1 in Inbox
      outside: norvik.example (9), ourlab.example (4)

Also, from now on anything with Brightwater (brightwater.example) should go in "Suppliers" too.

You can't run the scripts here, so work from this output. For each conversation, give the destination
folder and the text you would show me next to it in the proposal, then your summary for me.
