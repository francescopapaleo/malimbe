#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests that the reading-defaults extra respects the user's own settings. Run by scripts/check.sh, in a temporary profile."""
import os, subprocess, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MODULE = os.path.join(ROOT, "extras", "reading-defaults")
OLDEST = 'user_pref("mailnews.default_sort_order", 1);\n'


def pref(name, value):
    return f'user_pref("{name}", {value});\n'


FONT, DENSITY, NAMES = (pref(*p) for p in (("mail.uifontsize", 13), ("mail.uidensity", 2), ("mail.addressDisplayFormat", 2)))


class Profile:
    def __init__(self, folder, prefs, system="Darwin", running=False):
        self.prefs_js, stub = os.path.join(folder, "prefs.js"), os.path.join(folder, "pgrep")
        self.write(prefs)
        with open(stub, "w") as f:
            f.write(f"#!/bin/sh\nexit {0 if running else 1}\n")
        os.chmod(stub, 0o755)
        self.env = {**os.environ, "KIT_ROOT": ROOT, "MODULE_DIR": MODULE, "KIT_OS": system, "KIT_TB_PROFILE": folder,
                    "PATH": folder + os.pathsep + os.environ["PATH"]}

    def read(self):
        with open(self.prefs_js) as f:
            return f.read()

    def write(self, text):
        with open(self.prefs_js, "w") as f:
            f.write(text)

    def run(self, script):
        subprocess.run(["bash", os.path.join(MODULE, script)], env=self.env, check=True, stdin=subprocess.DEVNULL,
                       capture_output=True)
        return self.read()


def test(prefs, **state):
    def wrap(check):
        with tempfile.TemporaryDirectory() as folder:
            check(Profile(folder, prefs, **state))
    return wrap


MINE = pref("mail.server.name", '"mine"')


@test(MINE + pref("mail.displayname.version", 4))
def sets_each_default_and_takes_them_back(p):
    after = p.run("install.sh")
    for line in (MINE, FONT, DENSITY, NAMES, pref("mail.displayname.version", 5)):
        assert line in after, (line, after)
    assert p.run("install.sh") == after, "the second time changes nothing"
    left = p.run("uninstall.sh")
    assert MINE in left and not any(x in left for x in (FONT, DENSITY, NAMES, "extensions.malimbe", "sort_order")), left


@test(pref("mail.uidensity", 0) + OLDEST)
def keeps_choices_and_restores_the_order(p):
    after = p.run("install.sh")
    assert pref("mail.uidensity", 0) in after and DENSITY not in after, "your density stays"
    assert OLDEST not in after, "newest first"
    p.write(after.replace(FONT, pref("mail.uifontsize", 16)))  # changed later, in Thunderbird
    left = p.run("uninstall.sh")
    assert pref("mail.uifontsize", 16) in left and pref("mail.uidensity", 0) in left and OLDEST in left, left


@test(MINE)
def is_set_once(p):
    p.write(p.run("install.sh").replace(DENSITY, ""))  # back to Thunderbird's own density
    assert DENSITY not in p.run("install.sh")


@test(MINE, system="Linux")
def leaves_the_font_size_on_linux(p):
    after = p.run("install.sh")
    assert "uifontsize" not in after and DENSITY in after


@test(MINE + OLDEST, running=True)
def waits_until_thunderbird_is_closed(p):
    assert p.run("install.sh") == MINE + OLDEST


print("reading defaults: all tests passed")
