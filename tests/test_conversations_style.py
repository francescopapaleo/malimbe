#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests that the conversations-style extra comes and goes without touching the user's own styles and settings.
Run by scripts/check.sh, in a temporary profile."""
import os, re, subprocess, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MODULE = os.path.join(ROOT, "extras", "conversations-style")
SETTING = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n'
SHEET = "malimbe-conversations.css"


def read(path):
    with open(path) as f:
        return f.read()


def check(prefs, own_css=None, other_sheet=False, running=False):
    """Installs twice, uninstalls, and compares the profile with what it was."""
    with tempfile.TemporaryDirectory() as tmp:
        chrome, user = os.path.join(tmp, "chrome"), os.path.join(tmp, "chrome", "userContent.css")
        prefs_js, stub = os.path.join(tmp, "prefs.js"), os.path.join(tmp, "pgrep")
        os.makedirs(chrome)
        files = {prefs_js: prefs, stub: f"#!/bin/sh\nexit {0 if running else 1}\n"}
        if own_css is not None:
            files[user] = own_css
        if other_sheet:
            files[os.path.join(chrome, "userChrome.css")] = "/* mine */\n"
        for path, text in files.items():
            with open(path, "w") as f:
                f.write(text)
        os.chmod(stub, 0o755)
        env = {**os.environ, "KIT_ROOT": ROOT, "MODULE_DIR": MODULE, "KIT_OS": "Darwin", "KIT_TB_PROFILE": tmp,
               "PATH": tmp + os.pathsep + os.environ["PATH"]}

        def run(script):
            subprocess.run(["bash", os.path.join(MODULE, script)], env=env, check=True, stdin=subprocess.DEVNULL,
                           capture_output=True)

        run("install.sh")
        if running:
            assert read(prefs_js) == prefs and not os.path.exists(os.path.join(chrome, SHEET)), "Thunderbird is open"
            return
        run("install.sh")
        assert read(user) == f'@import url("{SHEET}");\n' + (own_css or ""), read(user)
        assert read(prefs_js).count(SETTING) == 1 and os.path.isfile(os.path.join(chrome, SHEET))
        sheet = read(os.path.join(chrome, SHEET))
        assert sheet.startswith(css) and mail in sheet and sheet.count("@-moz-document") == 2, "both styles, once"
        assert sheet.count("{") == sheet.count("}"), "every block is closed"
        assert re.search(r'\n@-moz-document url-prefix\("imap://"\), url-prefix\("mailbox://"\)[^{]* \{\n', sheet)
        run("uninstall.sh")
        assert not os.path.exists(os.path.join(chrome, SHEET))
        assert (read(user) if os.path.exists(user) else None) == (own_css or None)
        left = prefs + (SETTING if SETTING not in prefs and (own_css or other_sheet) else "")
        assert read(prefs_js) == left, read(prefs_js)


css, mail = read(os.path.join(MODULE, "style.css")), read(os.path.join(ROOT, "addon", "reading", "mail.css"))
OTHER = 'user_pref("mail.uidensity", 2);\n'
check(OTHER)
check(OTHER + SETTING)  # the user had already turned stylesheets on: they stay on
check(OTHER, own_css="body { color: red }\n\n/* mine */\n")
check(OTHER, other_sheet=True)
check(OTHER, running=True)

assert css.count("@-moz-document") == 1 and '@-moz-document url-prefix("chrome://conversations/") {' in css
assert not any(x in css + mail for x in ("url(", "@import")), "the styles load nothing"
print("conversations style: all tests passed")
