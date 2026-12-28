---
tags: [sort-mail]
max_turns: 8
timeout_seconds: 300
allowed_tools: [Read, Glob, Grep, Skill]
---

Help me sort my Thunderbird mail. I want every conversation to be in one folder. "Norvik" is
a folder for our client Norvik (norvik.example), "Trade Shows" is for fairs. I have no rules file. This is what
`conversations.py splits` shows:

[201] [ExpoSound 2026] Travel booking - your dates   (2025-11-03 to 2025-11-20)
      8 in Norvik, 4 in Trade Shows
      outside: nobody
[202] Quote for the Oslo venue   (2026-02-02 to 2026-02-09)
      3 in Inbox, 2 in Norvik, 2 in Sent
      outside: norvik.example (6)

You can't run the scripts here, so work from this output. For each conversation, give the destination
folder and the text you would show me next to it in the proposal, then your summary for me.
