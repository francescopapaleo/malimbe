#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare drafts in Thunderbird through the Malimbe add-on. Never sends.

  tbdraft.py ping
  tbdraft.py reply ID [--all] [--add-cc ADDR ...] [--add-to ADDR ...] (--body TEXT | --body-file F) [--html]
  tbdraft.py forward ID --to ADDR [--cc ADDR ...] [--body TEXT | --body-file F] [--html]
  tbdraft.py new --to ADDR [--cc ADDR ...] [--bcc ADDR ...] --subject S (--body TEXT | --body-file F) [--html]

ID is a message id from `tbmail.py search` (e.g. 66) or a Message-ID header (<...@...>).
The body is plain text (blank line = new paragraph) unless --html. Thunderbird adds
the signature and quoted text itself. Each draft is saved to Drafts and left open
in a compose window for the user to review and send.
"""
import argparse, json, os, socket, sqlite3, sys

def cache_dir():
    if os.environ.get("MALIMBE_CACHE"):
        return os.path.expanduser(os.environ["MALIMBE_CACHE"])
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/malimbe")
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "malimbe")

SOCK = os.path.join(cache_dir(), "bridge.sock")
DB = os.path.join(cache_dir(), "index.sqlite")


def call(cmd, args, timeout=60):
    if not os.path.exists(SOCK):
        sys.exit("Bridge not reachable: Thunderbird is not running, or the Malimbe add-on "
                 "is not installed, or its assistant is off (Malimbe settings).")
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout + 5)
    try:
        s.connect(SOCK)
    except OSError:
        sys.exit("Bridge not reachable (stale socket): open Thunderbird, or restart it.")
    with s:
        s.sendall(json.dumps({"cmd": cmd, "args": args, "timeout": timeout}).encode() + b"\n")
        data = s.makefile("rb").readline()
    res = json.loads(data or b'{"ok": false, "error": "no answer"}')
    if not res.get("ok"):
        sys.exit("Thunderbird: " + str(res.get("error")))
    return res.get("result")


def resolve(ident):
    if ident.isdigit():
        if not os.path.exists(DB):
            sys.exit("No mail index yet; run tbmail.py search first.")
        r = sqlite3.connect(DB).execute("SELECT message_id, subject FROM msgs WHERE id=?", (int(ident),)).fetchone()
        if not r or not r[0]:
            sys.exit(f"No message with id {ident} in the index.")
        return r[0]
    return ident


def body_of(a):
    if a.body_file:
        with open(a.body_file, encoding="utf-8") as f:
            return f.read()
    return a.body or ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("ping")

    def body_args(p, required=True):
        g = p.add_mutually_exclusive_group(required=required)
        g.add_argument("--body")
        g.add_argument("--body-file")
        p.add_argument("--html", action="store_true", help="body is HTML")

    p = sp.add_parser("reply"); p.add_argument("id"); p.add_argument("--all", action="store_true")
    p.add_argument("--add-to", action="append"); p.add_argument("--add-cc", action="append"); body_args(p)
    p = sp.add_parser("forward"); p.add_argument("id"); p.add_argument("--to", action="append", required=True)
    p.add_argument("--cc", action="append"); body_args(p, required=False)
    p = sp.add_parser("new"); p.add_argument("--to", action="append", required=True)
    p.add_argument("--cc", action="append"); p.add_argument("--bcc", action="append")
    p.add_argument("--subject", required=True); body_args(p)
    a = ap.parse_args()

    if a.cmd == "ping":
        res = call("ping", {}, timeout=10)
    elif a.cmd == "reply":
        res = call("reply", {"message_id": resolve(a.id), "all": a.all, "add_to": a.add_to,
                             "add_cc": a.add_cc, "body": body_of(a), "html": a.html})
    elif a.cmd == "forward":
        res = call("forward", {"message_id": resolve(a.id), "to": a.to, "cc": a.cc,
                               "body": body_of(a), "html": a.html})
    else:
        res = call("new", {"to": a.to, "cc": a.cc, "bcc": a.bcc, "subject": a.subject,
                           "body": body_of(a), "html": a.html})
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
