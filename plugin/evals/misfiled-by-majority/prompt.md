---
tags: [sort-mail]
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

Help me sort my Thunderbird mail. I want every conversation to be in one folder. "Norvik" is a
folder for our client Norvik (norvik.example). I have no rules file. This is what `conversations.py splits` shows:

[101] PO 2291   (2026-03-02 to 2026-04-10)
      18 in Norvik, 4 in Inbox
      outside: norvik.example (20)
[102] Licence server fault   (2026-05-04 to 2026-05-19)
      14 in Norvik, 2 in Inbox
      outside: tessaly.example (15)
[103] Hotel invoices   (2026-06-01 to 2026-06-03)
      2 in Norvik, 1 in Inbox
      outside: nobody

You can't run the scripts here, so work from this output. For each conversation, give the destination
folder and the text you would show me next to it in the proposal, then your summary for me.
