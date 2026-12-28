#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks the packaged add-ons against the rules of addons.thunderbird.net (see STORE.md). Run by scripts/check.sh.

Builds them without the chat, as a release does, and reads the .xpi files.
"""
import json, os, re, shutil, subprocess, tempfile, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
# What shows that a permission is used. A permission missing here fails the test: only ask for what's needed.
USED_BY = {
    "accountsFolders": r"messenger\.folders\.create\(",
    "accountsRead": r"messenger\.accounts\.list\(",
    "addressBooks": r"messenger\.contacts\.",
    "compose": r"messenger\.composeScripts\.",
    "compose.save": r"messenger\.compose\.saveMessage\(",
    "menus": r"messenger\.menus\.create\(",
    "messagesModify": r"messenger\.messageDisplayScripts\.",
    "messagesMove": r"messenger\.messages\.move\(",
    "messagesRead": r"messenger\.messages\.getHeaders\(",
    "nativeMessaging": r"messenger\.runtime\.connectNative\(",
    "notifications": r"messenger\.notifications\.create\(",
    "storage": r"messenger\.storage\.local\.",
    # Required by the store when mail can reach a third party. No API needs it: the consent does.
    "sensitiveDataUpload": r'permissions: \["nativeMessaging", "sensitiveDataUpload"\]',
}
UNSAFE = {
    "remote code": r"""(?:src|href)=["'](?:https?:)?//|import\(|importScripts|@import|url\(\s*["']?(?:https?:)?//""",
    "network access": r"\bfetch\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon",
    "code from text": r"\beval\(|new Function|setTimeout\(\s*[\"'`]",
    "HTML from text": r"(?:inner|outer)HTML\s*\+?=|insertAdjacentHTML|document\.write",
}


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def build():
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("addon", "theme", "scripts"):
            shutil.copytree(os.path.join(ROOT, name), os.path.join(tmp, name))
        shutil.copy(os.path.join(ROOT, "LICENSE"), tmp)
        run = subprocess.run([os.path.join(tmp, "scripts", "build.sh")], capture_output=True, text=True, check=True)
        packages = {}
        for path in run.stdout.split():
            with zipfile.ZipFile(path) as z:
                files = {n: z.read(n).decode() for n in z.namelist() if not n.endswith("/")}
            packages[json.loads(files["manifest.json"])["browser_specific_settings"]["gecko"]["id"]] = files
        return packages


def references(name, text):
    """The packaged files that a file loads."""
    folder = os.path.dirname(name)
    for ref in re.findall(r"""(?:src=|href=|from |file: |stylesheet": |url: [`"']|(?:page|icon|32)": |(?:STYLE|SCRIPT) = ")["'`]?([\w./-]+\.\w+)""", text):
        yield ref.lstrip("/") if ref.startswith("/") or name == "manifest.json" else os.path.normpath(os.path.join(folder, ref))


packages = build()
assert set(packages) == {"main@malimbe", "theme@malimbe"}, "the IDs never change, and the chat is left out"
for files in packages.values():
    manifest = json.loads(files["manifest.json"])
    assert not re.search("thunderbird|mozilla|firefox|claude|anthropic", manifest["name"], re.I), "no trademark in the name"
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]) and len(manifest["description"]) <= 250
    assert "update_url" not in manifest["browser_specific_settings"]["gecko"], "the store updates it"
    used, todo = {"LICENSE"}, ["manifest.json"]
    while todo:
        name = todo.pop()
        if name in used:
            continue
        assert name in files, f"missing file: {name}"
        used.add(name)
        todo += references(name, files[name])
    assert used == set(files), f"files nobody loads: {set(files) - used}"
    for name, text in files.items():
        if name == "LICENSE":
            continue
        assert max(map(len, text.splitlines())) < 400, f"{name} looks minified"
        for what, pattern in UNSAFE.items():
            assert not re.search(pattern, text), f"{what} in {name}"

main = packages["main@malimbe"]
manifest = json.loads(main["manifest.json"])
code = "\n".join(text for name, text in main.items() if name.endswith(".js"))
asked = manifest["permissions"] + manifest["optional_permissions"]
for permission in asked:
    assert permission in USED_BY, f"explain what {permission} is for"
    assert re.search(USED_BY[permission], code), f"{permission} is never used"
assert "experiment_apis" not in manifest
for permission in asked:
    assert f"`{permission}`" in read("STORE.md"), f"{permission} isn't explained in STORE.md"

# Consent: off by default, says what is shared and with whom, can be refused and withdrawn.
page, script = main["settings/settings.html"], main["settings/settings.js"]
for text in ('id="consent" hidden', "What is shared", "Anthropic", 'id="agree"', 'id="cancel"'):
    assert text in page, text
assert "permissions.remove(NEEDED)" in script
privacy = read("PRIVACY.md")
for text in ("native messaging", "Anthropic", "Turning it off"):
    assert text in privacy, f"PRIVACY.md: {text}"
print("store rules: all tests passed")
