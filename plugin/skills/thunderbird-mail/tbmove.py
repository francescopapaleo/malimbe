#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Propose moving messages to folders, through the Malimbe add-on. Never moves by itself.

  tbmove.py propose FILE    open the proposal in Thunderbird, for the user to review and approve
  tbmove.py status          what the user did with the latest proposal

FILE is JSON:
  {"moves": [{"to": "Acme", "title": "Quote for the hall", "why": "same project", "ids": [66, "<a@b>"]}]}

"to" is "Inbox", a folder name, or a path such as "Clients/Acme". A folder that doesn't exist
is created at the top level when the user approves. "ids" are message ids from `tbmail.py search`
or Message-ID headers. "title" and "why" are optional and shown to the user.
"""
import argparse, json, sys

from tbdraft import call, resolve


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("propose").add_argument("file")
    sp.add_parser("status")
    a = ap.parse_args()
    if a.cmd == "status":
        res = call("moves_status", {}, timeout=10)
    else:
        try:
            with open(a.file, encoding="utf-8") as f:
                moves = [{"to": m["to"], "title": m.get("title"), "why": m.get("why"),
                          # The same message can be indexed twice: keep one of each.
                          "message_ids": list(dict.fromkeys(resolve(str(i)).strip().strip("<>") for i in m["ids"]))}
                         for m in json.load(f)["moves"]]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            sys.exit(f"Can't read the proposal ({type(e).__name__}: {e}). See --help for the format.")
        res = call("propose_moves", {"moves": moves}, timeout=180)
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
