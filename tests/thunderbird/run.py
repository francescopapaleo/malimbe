#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests the add-on and the theme in a real Thunderbird, without a window and in a throwaway profile.

  tests/thunderbird/run.py [/path/to/thunderbird]

Your own Thunderbird and its profile aren't touched. No mail is sent: the account's server doesn't exist.
Not part of scripts/check.sh, because it needs Thunderbird. Run it before every release.
"""
import json, os, queue, shutil, subprocess, sys, tempfile, threading, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
MAC = "/Applications/Thunderbird.app/Contents/MacOS/thunderbird"
LIMIT = 60  # seconds
HOST = "mail.invalid"
PREFS = {
    "ldap_2.servers.osx.dirType": -1,  # leaves the contacts of the Mac alone
    "extensions.autoDisableScopes": 0, "browser.dom.window.dump.enabled": True, "app.update.enabled": False,
    "datareporting.policy.dataSubmissionEnabled": False, "mail.provider.suppress_dialog_on_startup": True,
    "network.proxy.type": 1, "network.proxy.http": "127.0.0.1", "network.proxy.http_port": 9,
    "network.proxy.ssl": "127.0.0.1", "network.proxy.ssl_port": 9,
    "mail.accountmanager.accounts": "account1", "mail.accountmanager.defaultaccount": "account1",
    "mail.account.account1.server": "server1", "mail.account.account1.identities": "id1",
    "mail.server.server1.type": "pop3", "mail.server.server1.hostname": HOST, "mail.server.server1.userName": "me",
    "mail.server.server1.name": "Test", "mail.server.server1.directory-rel": f"[ProfD]Mail/{HOST}",
    "mail.server.server1.login_at_startup": False, "mail.server.server1.check_new_mail": False,
    "mail.identity.id1.useremail": "me@example.com", "mail.identity.id1.fullName": "Me", "mail.identity.id1.valid": True,
    "mail.identity.id1.fcc_folder": f"mailbox://me@{HOST}/Sent",
}


def prepare(profile):
    """A new profile with the theme, and a copy of the add-on that also runs e2e.js."""
    mail, extensions = os.path.join(profile, "Mail", HOST), os.path.join(profile, "extensions")
    os.makedirs(mail)
    os.makedirs(extensions)
    for name in ("Inbox", "Sent", "Trash"):
        open(os.path.join(mail, name), "w").close()
    with open(os.path.join(profile, "user.js"), "w") as f:
        f.writelines(f"user_pref({json.dumps(k)}, {json.dumps(v)});\n" for k, v in PREFS.items())
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "addon")
        shutil.copytree(os.path.join(ROOT, "addon"), copy)
        shutil.copy(os.path.join(HERE, "e2e.js"), os.path.join(copy, "background"))
        with open(os.path.join(copy, "background", "background.html"), "a") as f:
            f.write('<script type="module" src="e2e.js"></script>\n')
        path = os.path.join(copy, "manifest.json")
        with open(path) as f:
            manifest = json.load(f)
        manifest["permissions"].append("messagesImport")  # to put test messages in the folders
        with open(path, "w") as f:
            json.dump(manifest, f)
        for folder, addon in ((copy, "main@malimbe"), (os.path.join(ROOT, "theme"), "theme@malimbe")):
            with zipfile.ZipFile(os.path.join(extensions, addon + ".xpi"), "w") as z:
                for parent, _, files in os.walk(folder):
                    for name in files:
                        if not name.startswith("."):
                            full = os.path.join(parent, name)
                            z.write(full, os.path.relpath(full, folder))


def main():
    program = sys.argv[1] if len(sys.argv) > 1 else shutil.which("thunderbird") or MAC
    if not os.path.isfile(program):
        sys.exit("Thunderbird not found: give its path.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        prepare(profile)
        tb = subprocess.Popen([program, "--headless", "--no-remote", "--profile", profile], text=True, errors="replace",
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        lines, log, passed, done = queue.Queue(), [], 0, False
        threading.Thread(target=lambda: [lines.put(line) for line in tb.stdout], daemon=True).start()
        try:
            end = time.time() + LIMIT
            while not done and time.time() < end and (tb.poll() is None or not lines.empty()):
                try:
                    line = lines.get(timeout=0.5).rstrip()
                except queue.Empty:
                    continue
                log.append(line)
                if "MALIMBE-E2E " in line:
                    result = line.split("MALIMBE-E2E ", 1)[1]
                    done = result == "done"
                    passed += result.startswith("ok ")
                    if not done:
                        print(result, flush=True)
            time.sleep(1)
            with open(os.path.join(profile, "extensions.json")) as f:
                addons = {a["id"]: a for a in json.load(f)["addons"]}
        finally:
            tb.terminate()
            try:
                tb.wait(10)
            except subprocess.TimeoutExpired:
                tb.kill()
                tb.wait()
    theme = addons.get("theme@malimbe")
    if not theme or theme["type"] != "theme" or theme["appDisabled"]:
        sys.exit("FAILED Thunderbird doesn't accept the theme")
    print("ok Thunderbird accepts the theme")
    if not done or passed != 4:
        print("\n".join(log[-25:]), file=sys.stderr)
        sys.exit("FAILED" if done else f"FAILED: not finished after {LIMIT} seconds")
    print("thunderbird: all tests passed")


if __name__ == "__main__":
    main()
