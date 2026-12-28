#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests mail search (tbmail.py), and drafts and moves through the helper (bridge.py). Run by scripts/check.sh.

The profile and its mail are made up. The test plays Thunderbird's part at the other end of the helper.
"""
import json, os, socket, stat, struct, subprocess, sys, tempfile, threading

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TOOLS = os.path.join(ROOT, "plugin", "skills", "thunderbird-mail")
BOUNDARY = "=_b"


def message(mid, subject, body, sender="Ann <ann@acme.example>", date="Mon, 02 Mar 2026 10:00:00 +0000", extra="",
            status="0001", kind="text/plain; charset=utf-8"):
    return (f"From - Mon Mar  2 10:00:00 2026\nX-Mozilla-Status: {status}\nMessage-ID: <{mid}>\nDate: {date}\n"
            f"From: {sender}\nTo: me@example.com\nSubject: {subject}\n{extra}Content-Type: {kind}\n\n{body}\n\n").encode()


ATTACHED = (f"--{BOUNDARY}\nContent-Type: text/plain\n\nSee the plan.\n"
            f"--{BOUNDARY}\nContent-Type: application/pdf\nContent-Transfer-Encoding: base64\n"
            f"Content-Disposition: attachment; filename=\"../../plan.pdf\"\n\nUERG\n--{BOUNDARY}--")
INBOX = [
    message("1@x", "Survey", "The venue has a balcony.\n>From the street"),
    message("2@x", "=?utf-8?q?R=C3=A9ponse?=", "D\u00e9j\u00e0 vu", "Zo\u00e9 <zoe@other.example>", "Tue, 03 Mar 2026 10:00:00 +0000"),
    message("3@x", "Deleted", "ghost", status="0009"),
    message("4@x", "Page", "<style>p{hidden:1}</style><p>Visible&nbsp;<b>words</b></p><script>evil()</script>",
            kind="text/html; charset=utf-8"),
    message("5@x", "Plan", ATTACHED, kind=f'multipart/mixed; boundary="{BOUNDARY}"'),
]


def tool(name, *args, env, ok=True):
    run = subprocess.run([sys.executable, "-B", os.path.join(TOOLS, name), *args], env=env, capture_output=True,
                         text=True, timeout=30)
    assert (run.returncode == 0) == ok, (name, args, run.stdout, run.stderr)
    return run.stdout if ok else run.stderr


def test_search(tmp):
    profile = os.path.join(tmp, "profile")
    account = os.path.join(profile, "ImapMail", "imap.example.com")
    os.makedirs(os.path.join(account, "Clients.sbd"))
    inbox, sent = os.path.join(account, "INBOX"), os.path.join(account, "Clients.sbd", "Envoy&AOk-s")
    reply = message("6@x", "Re: Survey", "Thanks", "me@example.com", extra="In-Reply-To: <1@x>\nReferences: <1@x>\n")
    for path, mails in ((inbox, INBOX), (sent, [reply])):
        with open(path, "wb") as f:
            f.write(b"".join(mails))
        open(path + ".msf", "w").close()
    before = {p: os.stat(p).st_mtime_ns for p in (inbox, sent)}
    env = {**os.environ, "MALIMBE_PROFILE": profile, "MALIMBE_CACHE": os.path.join(tmp, "cache")}

    def search(*args):
        return {r["subject"]: r for r in json.loads(tool("tbmail.py", "search", *args, "--json", env=env))}

    assert set(search()) == {"Survey", "Réponse", "Page", "Plan", "Re: Survey"}, "deleted messages are left out"
    assert set(search("balcony")) == {"Survey"}
    assert set(search("deja")) == {"Réponse"}, "accents don't matter"
    assert set(search("ann@acme.example", "--until", "2026-03-02")) == {"Survey", "Page", "Plan"}, "@ and . are plain text"
    assert set(search("--from", "zoe", "--since", "2026-03-03")) == {"Réponse"}
    assert set(search("visible words")) == {"Page"} and not search("evil") and not search("hidden")
    assert search("--folder", "Clients/Envoyés")["Re: Survey"]["folder"] == "Clients/Envoyés"
    assert "Query error" in tool("tbmail.py", "search", '"open', env=env, ok=False)

    survey, plan = search()["Survey"]["id"], search("--attachment")["Plan"]
    assert plan["attachments"] == ["../../plan.pdf"]
    thread = json.loads(tool("tbmail.py", "thread", str(survey), "--json", env=env))
    assert [m["subject"] for m in thread] == ["Survey", "Re: Survey"], thread
    assert "balcony" in tool("tbmail.py", "show", str(survey), env=env)
    out = os.path.join(tmp, "deep", "er", "out")
    tool("tbmail.py", "save", str(plan["id"]), "--out", out, env=env)
    assert os.listdir(out) == ["_.._plan.pdf"], f"stays in the folder: {os.listdir(out)}"
    with open(os.path.join(out, "_.._plan.pdf"), "rb") as f:
        assert f.read() == b"PDF"

    assert {p: os.stat(p).st_mtime_ns for p in (inbox, sent)} == before, "never writes to Thunderbird's files"
    with open(inbox, "ab") as f:
        f.write(message("7@x", "New", "fresh"))
    assert set(search("fresh")) == {"New"}
    assert search()["Survey"]["id"] == survey, "ids stay the same when mail arrives"
    ids = {subject: r["id"] for subject, r in search().items()}
    with open(inbox, "wb") as f:  # Thunderbird compacted the folder, then a message arrived
        f.write(INBOX[1] + message("9@x", "Later", "new"))
    after = {subject: r["id"] for subject, r in search().items()}
    assert set(after) == {"Réponse", "Re: Survey", "Later"}
    assert after["Réponse"] == ids["Réponse"], "a message keeps its id"
    assert after["Later"] not in ids.values(), "an id is never used again for another message"
    os.remove(sent + ".msf")
    assert set(search()) == {"Réponse", "Later"}, "a removed folder leaves the index"
    return env, str(search()["Réponse"]["id"])


class Thunderbird(threading.Thread):
    """Reads the helper's requests and answers them as the add-on would."""

    def __init__(self, helper):
        super().__init__(daemon=True)
        self.helper, self.seen, self.answers = helper, [], {}

    def read(self):
        head = self.helper.stdout.read(4)
        return json.loads(self.helper.stdout.read(struct.unpack("<I", head)[0])) if len(head) == 4 else None

    def run(self):
        while (msg := self.read()) is not None:
            self.seen.append(msg)
            answer = self.answers.get(msg["cmd"], {"ok": True, "result": {"done": msg["cmd"]}})
            if answer is not None:
                data = json.dumps({"id": msg["id"], **answer}).encode()
                self.helper.stdin.write(struct.pack("<I", len(data)) + data)
                self.helper.stdin.flush()


def test_helper(tmp, env, ident):
    assert "not reachable" in tool("tbdraft.py", "ping", env=env, ok=False)
    helper = subprocess.Popen([sys.executable, "-B", os.path.join(ROOT, "helper", "bridge.py")], env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        tb = Thunderbird(helper)
        assert tb.read() == {"type": "hello"}
        tb.start()
        sock = os.path.join(env["MALIMBE_CACHE"], "bridge.sock")
        assert stat.S_IMODE(os.stat(sock).st_mode) == 0o600, "only the user can reach the helper"

        assert json.loads(tool("tbdraft.py", "ping", env=env)) == {"done": "ping"}
        tool("tbdraft.py", "reply", ident, "--all", "--body", "Merci", env=env)
        assert tb.seen[-1]["cmd"] == "reply" and tb.seen[-1]["args"]["message_id"].strip("<>") == "2@x", tb.seen[-1]
        assert tb.seen[-1]["args"]["all"] is True and tb.seen[-1]["args"]["body"] == "Merci"
        tb.answers["new"] = {"ok": False, "error": "'to' is required"}
        assert "'to' is required" in tool("tbdraft.py", "new", "--to", "", "--subject", "s", "--body", "b", env=env, ok=False)

        moves = os.path.join(tmp, "moves.json")
        with open(moves, "w") as f:
            json.dump({"moves": [{"to": "Acme", "ids": [int(ident), "<2@x>", "<8@x>"]}]}, f)
        tool("tbmove.py", "propose", moves, env=env)
        assert tb.seen[-1]["cmd"] == "propose_moves"
        assert tb.seen[-1]["args"]["moves"][0]["message_ids"] == ["2@x", "8@x"], "one of each"
        with open(moves, "w") as f:
            f.write('{"moves": [{"ids": []}]}')
        assert "Can't read the proposal" in tool("tbmove.py", "propose", moves, env=env, ok=False)

        def raw(line):
            with socket.socket(socket.AF_UNIX) as s:
                s.settimeout(10)
                s.connect(sock)
                s.sendall(line)
                return json.loads(s.makefile("rb").readline())

        assert "bad request" in raw(b"not json\n")["error"]
        tb.answers["ping"] = None
        assert "timed out" in raw(b'{"cmd": "ping", "timeout": 0.2}\n')["error"]
        helper.stdin.close()
        helper.wait(10)
        assert not os.path.exists(sock), "the helper leaves with Thunderbird"
        with open(os.path.join(env["MALIMBE_CACHE"], "bridge.log")) as f:
            assert "Merci" not in f.read(), "the log has no email text"
    finally:
        helper.kill()
        helper.wait()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir="/tmp") as folder:  # the path of a socket has to be short
        test_helper(folder, *test_search(folder))
    print("mail tools: all tests passed")
