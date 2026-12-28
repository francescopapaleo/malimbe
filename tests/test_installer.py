#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests how the installer handles extras made for an older Thunderbird. Run by scripts/check.sh.

Everything happens in a temporary folder, with stand-ins for curl and pgrep: no network, no real profile.
"""
import json, os, shutil, subprocess, tempfile, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ID = "gconversation@xulforum.org"
WARNING = "may say these are incompatible: Thunderbird Conversations."


def over(version, limit):
    script = '. "$0/scripts/lib.sh"; version_over "$1" "$2"'
    return subprocess.run(["bash", "-euc", script, ROOT, version, limit]).returncode == 0


for version, limit, expected in [
    ("162.0", "160.0a1", True), ("162.0", "164.0a1", False), ("160.0", "160.0a1", True), ("159.0.1", "160.0a1", False),
    ("164.0.2", "164.*", False), ("165.0", "164.*", True), ("162.0", "162.0", False), ("162.0.1", "162.0", True),
    ("162.0", "162", False), ("99.0", "160.0", False), ("162.0", "*", False), ("162.0", "", False), ("", "160.0", False),
]:
    assert over(version, limit) == expected, (version, limit)


def install(tmp, version, limit):
    """Installs the conversations extra in a new profile; returns what the installer printed."""
    shutil.rmtree(tmp, ignore_errors=True)
    kit, profile, bin_dir = (os.path.join(tmp, d) for d in ("kit", "profile", "bin"))
    for d in (profile, bin_dir, kit):
        os.makedirs(d)
    for name in ("addon", "extras", "scripts", "theme"):
        shutil.copytree(os.path.join(ROOT, name), os.path.join(kit, name))
    for name in ("install.sh", "LICENSE"):
        shutil.copy(os.path.join(ROOT, name), kit)
    if version:
        with open(os.path.join(profile, "compatibility.ini"), "w") as f:
            f.write(f"[Compatibility]\nLastVersion={version}_20260101000000/20260101000000\n")
    gecko = {"id": ID, **({"strict_max_version": limit} if limit else {})}
    xpi = os.path.join(tmp, "store.xpi")
    with zipfile.ZipFile(xpi, "w") as z:
        z.writestr("manifest.json", json.dumps({"browser_specific_settings": {"gecko": gecko}}, indent=2))
    stubs = {"curl": 'while [ "$1" != -o ]; do shift; done; cp "$STORE_XPI" "$2"', "pgrep": "exit 1"}
    for name, body in stubs.items():
        with open(os.path.join(bin_dir, name), "w") as f:
            f.write(f"#!/bin/sh\n{body}\n")
        os.chmod(os.path.join(bin_dir, name), 0o755)
    env = {**os.environ, "HOME": tmp, "STORE_XPI": xpi, "PATH": bin_dir + os.pathsep + os.environ["PATH"]}
    cmd = [os.path.join(kit, "install.sh"), "--no-assistant", "--profile", profile, "--with", "conversations"]
    run = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr
    for addon in (ID, "main@malimbe", "theme@malimbe"):
        assert os.path.isfile(os.path.join(profile, "extensions", addon + ".xpi")), run.stdout
    return run.stdout


with tempfile.TemporaryDirectory() as base:
    tmp = os.path.join(base, "t")
    assert WARNING in install(tmp, "162.0", "160.0a1")
    for version, limit in [("162.0", "164.0a1"), ("162.0", None), (None, "160.0a1")]:
        out = install(tmp, version, limit)
        assert "incompatible" not in out, (version, limit, out)
print("installer: all tests passed")
