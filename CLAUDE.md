# Malimbe

A Thunderbird add-on and its theme. Read `README.md` and `CONTRIBUTING.md`
for the layout, the rules and how to release.

- Treat this repository as public (it stays private until the first release): no real names, emails, company names,
  internal links or secrets, in files or commits.
- No AI features here, and mail never leaves Thunderbird. Projects that add them build on Malimbe with `--module`.
- The add-on must never send mail or move it without the user's click. `tests/test_safety.py` guards this.
- Never change the add-on IDs after the first release: Thunderbird treats a new ID as a separate add-on.
- Follow Thunderbird's add-on store rules in `STORE.md`; `tests/test_store.py` checks them. Explain any new permission
  there.
- Don't bundle third-party files. See `THIRD-PARTY-NOTICES.md`.
- Don't put Mozilla or Thunderbird in the product's name or logo.
- Run `scripts/check.sh` before committing, and `tests/thunderbird/run.py` when the add-on or the theme changed.
  Update the docs and `CHANGELOG.md` with every visible change.
