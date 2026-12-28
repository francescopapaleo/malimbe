# Contributing

- Run `scripts/check.sh` before you open a pull request. If you changed the add-on or the theme and have Thunderbird,
  also run `tests/thunderbird/run.py`: it clicks and types in a real one, in a throwaway profile.
- Follow the rules of Thunderbird's add-on store, in [STORE.md](STORE.md).
- Your contribution is under the project's licence, GPL-3.0-or-later. Sign off each commit with `git commit -s` to
  confirm the [Developer Certificate of Origin](https://developercertificate.org).
- Use invented names and `.example` addresses in code, tests and screenshots. Never include real emails.
- Don't add third-party code, fonts or images without agreeing on it first in an issue. Record each one in
  `THIRD-PARTY-NOTICES.md`.

These rules aren't open for change:

- The add-on never sends mail, and never asks for the permission to.
- Only the user's click moves messages.
- Anything that shares mail is off by default and asks first.
- The main add-on uses official Thunderbird APIs only.

## Layout

```
addon/      the Thunderbird add-on: background/ (one file per feature), settings/, accounts/
            (connecting calendars and contacts), assistant/, jira/, mentions/, reading/
theme/      the Thunderbird theme: colours in manifest.json, layout in theme.css
helper/     the local helper, started by Thunderbird
plugin/     the Claude Code plugin: mail search, drafts, sorting
extras/     optional tools: installers for other people's software, and a style for one of them
scripts/    build, checks, and code shared by the installer
tests/      run by scripts/check.sh: addon/ (its logic, in Node.js), test_*.py (everything else)
            thunderbird/ uses a real Thunderbird: run it by hand, GitHub does on every push
```

## Modules kept outside this repository

A team can add its own parts on top, such as a theme, without changing this repository:
`./install.sh --module /path/to/module`. A module is a folder with a `module.conf` like those in `extras/`, and
optionally `addon/` (an add-on to package and install), `install.sh` and `uninstall.sh`.
`./uninstall.sh --module /path/to/module` removes it.

## Releasing

1. Check that GitHub's tests pass on `main`, and read [STORE.md](STORE.md) if the release goes to the add-on store.
2. Raise the version in `addon/manifest.json`. If they changed, also raise it in `theme/manifest.json` and
   `plugin/.claude-plugin/plugin.json`.
3. Add a `## vX.Y.Z` section to `CHANGELOG.md`. It becomes the release notes.
4. Push the tag `vX.Y.Z`. GitHub runs the checks, builds the add-on and publishes the release.
