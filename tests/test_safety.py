#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks the promises made in PRIVACY.md and README.md against the code. Run by scripts/check.sh."""
import json, os, re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


manifest = json.loads(read("addon/manifest.json"))
always, optional = set(manifest["permissions"]), set(manifest["optional_permissions"])
assert not {"compose.send", "messagesDelete", "messagesModifyPermanent", "<all_urls>"} & (always | optional), "can't send or delete"
assert not {"nativeMessaging", "sensitiveDataUpload"} & always, "asked for when the assistant is turned on"
assert "experiment_apis" not in manifest, "the main add-on uses official APIs only"
assert re.search(r"\n  assistant: false,", read("addon/background/settings.js")), "the assistant is off by default"

# The one file with web addresses: shown to the user, or opened in the browser on a click.
PROVIDERS = "addon/accounts/providers.js"
hosts = set(re.findall(r"https?://[\w.${}-]+", read(PROVIDERS)))
assert hosts == {"https://sync.infomaniak.com", "https://config.infomaniak.com", "https://faq.infomaniak.com",
                 "https://dav.mailbusiness.ionos.${end}", "https://www.ionos.com"}, hosts

UNSAFE = r"https?://|\bfetch\(|XMLHttpRequest|WebSocket|\beval\(|innerHTML\s*="
for folder, _, files in os.walk(os.path.join(ROOT, "addon")):
    for name in files:
        if name.endswith((".js", ".html", ".css")):
            text = read(os.path.join(folder, name))
            if os.path.samefile(os.path.join(folder, name), os.path.join(ROOT, PROVIDERS)):
                text = text.replace("https://", "")
            assert not re.search(UNSAFE, text), f"network or unsafe code in {name}"

theme = json.loads(read("theme/manifest.json"))
assert not {"permissions", "optional_permissions", "background", "experiment_apis"} & set(theme), "the theme is only a look"
assert not re.search(r"url\(|@import", read("theme/theme.css")), "the theme loads nothing"

oldest = manifest["browser_specific_settings"]["gecko"]["strict_min_version"]
assert f'version: ["{oldest}esr", "latest"]' in read(".github/workflows/check.yml"), "GitHub tests the oldest version we support"

commands = set(re.findall(r'case "(\w+)"', read("addon/background/assistant.js")))
assert commands == {"ping", "reply", "forward", "new", "propose_moves", "moves_status"}, commands
print("safety: all tests passed")
