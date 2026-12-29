# Security

## Reporting a problem

Please don't open a public issue. Use *Security → Report a vulnerability* on the project's GitHub page.
Use invented emails in your report, never real ones.

## Limits built into the add-on

- It doesn't have the permission to send mail, or to delete it permanently.
- Messages move only when the user picks a folder in *Move Conversation To*.
- It makes no network requests and starts no other program.

`tests/test_safety.py` checks these on every change.
