#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests conversations.py on a made-up Thunderbird profile. Run by scripts/check.sh."""
import json, os, sqlite3, subprocess, sys, tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "plugin", "skills", "sort-mail", "scripts",
                      "conversations.py")
ME = "imap://me%40example.com@imap.example.com/"
FOLDERS = {"Inbox": "INBOX", "Sent": "Objets envoy&AOk-s", "Trash": "Corbeille", "Starred": "Starred",
           "ACME": "ACME", "Shows": "Trade Shows", "Cafe": "Caf&AOk-"}
# conversation, message, folder, subject, sender
MAIL = [
    (1, "a1", "Inbox", "Quote", "ann@acme.example"), (1, "a2", "ACME", "Re: Quote", "me@example.com"),
    (1, "a3", "Sent", "Re: Quote", "me@example.com"), (1, "a4", "Trash", "Re: Quote", "ann@acme.example"),
    (2, "b1", "ACME", "Only sent left", "ann@acme.example"), (2, "b2", "Sent", "Re: Only sent left", "me@example.com"),
    (3, "c1", "Shows", "Travel", "bob@other.example"), (3, "c2", "ACME", "Re: Travel", "me@example.com"),
    (4, "d1", "Inbox", "Never filed", "bob@other.example"), (4, "d2", "Starred", "Never filed", "bob@other.example"),
    (5, "e1", "Cafe", "ACMEX news", "bob@other.example"),
]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "ImapMail"))
        with open(os.path.join(tmp, "prefs.js"), "w") as f:
            f.write('user_pref("mail.identity.id1.useremail", "me@example.com");\n'
                    f'user_pref("mail.identity.id1.fcc_folder", "{ME}Objets envoy&AOk-s");\n'
                    'user_pref("mail.server.server1.trash_folder_name", "Corbeille");\n')
        with open(os.path.join(tmp, "virtualFolders.dat"), "w") as f:
            f.write(f"version=1\nuri={ME}Starred\n")
        db = sqlite3.connect(os.path.join(tmp, "global-messages-db.sqlite"))
        db.executescript("""
            CREATE TABLE messages (id INTEGER PRIMARY KEY, folderID INTEGER, conversationID INTEGER, date INTEGER,
                                   headerMessageID TEXT, deleted INTEGER DEFAULT 0);
            CREATE TABLE folderLocations (id INTEGER PRIMARY KEY, folderURI TEXT, name TEXT);
            CREATE TABLE messagesText_content (docid INTEGER PRIMARY KEY, c0body, c1subject, c2attachmentNames,
                                               c3author, c4recipients);""")
        names = list(FOLDERS)
        db.executemany("INSERT INTO folderLocations VALUES (?,?,?)", [(i, ME + FOLDERS[n], n) for i, n in enumerate(names)])
        for i, (conv, mid, folder, subject, sender) in enumerate(MAIL):
            db.execute("INSERT INTO messages VALUES (?,?,?,?,?,0)", (i, names.index(folder), conv, (i + 1) * 10**15, mid + "@x"))
            db.execute("INSERT INTO messagesText_content VALUES (?,?,?,?,?,?)", (i, "", subject, "", sender, "me@example.com"))
        db.commit()
        db.close()

        def run(*args, ok=True):
            r = subprocess.run([sys.executable, "-B", SCRIPT, *args], capture_output=True, text=True,
                               env={**os.environ, "MALIMBE_PROFILE": tmp, "MALIMBE_RULES": os.path.join(tmp, "rules.md")})
            assert (r.returncode == 0) == ok, (args, r.stdout, r.stderr)
            return r.stdout if ok else r.stderr

        def ids(*args):
            return {r["id"]: r for r in json.loads(run(*args, "--json"))}

        splits = ids("splits")
        assert set(splits) == {1, 3}, splits
        assert splits[1]["folders"] == {"Inbox": 1, "ACME": 1, "Objets envoyés": 1}, splits[1]
        assert splits[1]["outside"] == {"acme.example": 1} and splits[1]["largest_folder"] == "ACME"
        assert splits[3]["largest_folder"] is None, "evenly split"
        assert "evenly split" in run("splits")
        assert set(ids("find", "--people", "acme.example")) == {1, 2}
        assert set(ids("find", "--subject", "acme")) == set(), "whole words only"
        assert set(ids("find", "--folder", "Café")) == {5}

        shown = run("show", "1")
        assert "ACME  | me@example.com | Re: Quote" in shown and "other conversations with acme.example: 1 in ACME" in shown, shown
        assert "No conversation 99" in run("show", "99", ok=False)
        assert "ACME   (me@example.com@imap.example.com): 3 conversations, 0 with nobody" in run("folders"), run("folders")
        with open(os.path.join(tmp, "rules.md"), "w") as f:
            f.write("- Our own domains: example.net, bob@other.example.\n")
        assert ids("splits")[3]["outside"] == {}, "domains in the rules are ours"

        decisions, out = os.path.join(tmp, "d.json"), os.path.join(tmp, "out.json")

        def plan(*entries, ok=True):
            with open(decisions, "w") as f:
                json.dump(list(entries), f)
            text = run("plan", decisions, "--out", out, ok=ok)
            if not ok:
                return text, None
            with open(out) as f:
                return text, {m["to"]: m["ids"] for m in json.load(f)["moves"]}

        _, moves = plan({"id": 1, "to": "acme"}, {"id": 3, "to": "Trade Shows"})
        assert moves == {"acme": ["a1@x"], "Trade Shows": ["c2@x"]}, moves
        text, moves = plan({"id": 1, "to": "OEM"})
        assert moves == {"OEM": ["a1@x", "a2@x"]} and "Not found among folders" in text, "Sent and Trash stay"
        _, moves = plan({"id": 1, "to": "Inbox", "only_from": ["ACME"]})
        assert moves == {"Inbox": ["a2@x"]}, moves
        assert "listed twice" in plan({"id": 1, "to": "A"}, {"id": 1, "to": "B"}, ok=False)[0]
        assert "No conversation 99" in plan({"id": 99, "to": "A"}, ok=False)[0]
    print("conversations.py: all tests passed")


if __name__ == "__main__":
    main()
