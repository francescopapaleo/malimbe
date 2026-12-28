#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find conversations and where their messages are, to prepare moves. Read-only.

  conversations.py splits [--json]             conversations filed in a folder, but not entirely
  conversations.py find [--people X,Y] [--subject X,Y] [--folder NAME] [--json]
                                               conversations with these people (part of an address),
                                               words in a subject, or messages in a folder
  conversations.py show ID [ID ...]            each message: date, folder, sender, subject, start of the text;
                                               and where other mail with the same outside people is filed
  conversations.py folders                     every folder, with who takes part in its conversations
  conversations.py plan DECISIONS --out FILE   turn decisions into a proposal for `tbmove.py propose`

DECISIONS is JSON: [{"id": 1234, "to": "Suppliers", "why": "With Acme"}]. "id" is the number shown by
splits and find. The plan holds every message of the conversation that isn't in "to" yet. Add
"only_from": ["Inbox"] to move only the messages in those folders.

Our own domains come from Thunderbird's accounts and from the "Our own domains:" line of the user's
mail-rules.md, so that colleagues don't count as outside people. That line can also hold full addresses,
such as a colleague's private one.

Reads a copy of Thunderbird's search index (global-messages-db.sqlite), which follows moves, unlike
the mail files. Messages in Sent, Drafts, Trash, Junk and Archive are never part of a plan.
"""
import argparse, json, os, re, shutil, sqlite3, sys, tempfile
from collections import Counter
from datetime import datetime
from urllib.parse import unquote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "thunderbird-mail"))
from tbmail import find_profile, mutf7

RULES = os.path.expanduser("~/.config/malimbe/mail-rules.md")
# Shared by many unrelated people: only the full address says who it is.
PUBLIC = {"gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "yahoo.com", "yahoo.fr",
          "icloud.com", "me.com", "orange.fr", "wanadoo.fr", "free.fr", "gmx.de", "gmx.net", "libero.it"}

SENT = {"sent", "sent messages", "sent items", "objets envoyés", "messages envoyés", "envoyés",
        "éléments envoyés", "posta inviata", "inviata", "enviados", "gesendet"}
OWN = set()  # our own domains, and colleagues' private addresses; filled in by main()
IGNORED = {"drafts", "brouillons", "bozze", "borradores", "entwürfe", "trash", "deleted messages",
           "deleted items", "corbeille", "cestino", "papelera", "papierkorb", "junk", "spam", "junk e-mail",
           "indésirables", "courrier indésirable", "templates", "modèles", "archive", "archives",
           "unsent messages", "outbox"}


def read_prefs(profile):
    prefs = {}
    try:
        with open(os.path.join(profile, "prefs.js"), encoding="utf-8", errors="replace") as f:
            for name, value in re.findall(r'^user_pref\("([^"]+)", "(.*)"\);$', f.read(), re.M):
                prefs[name] = value.replace('\\"', '"').replace("\\\\", "\\")
    except OSError:
        pass
    return prefs


class Folders:
    """Tells the user's own folders from Sent, Trash and the like."""

    def __init__(self, profile):
        prefs = read_prefs(profile)
        uris = lambda pattern: {unquote(v) for k, v in prefs.items() if re.fullmatch(pattern, k)}
        self.sent = uris(r"mail\.identity\.\w+\.fcc_folder")
        self.ignored = uris(r"mail\.identity\.\w+\.(draft|archive|stationery)_folder"
                            r"|mail\.server\.\w+\.spamActionTargetFolder")
        self.trash = {mutf7(v).lower() for k, v in prefs.items() if k.endswith(".trash_folder_name")}
        try:
            with open(os.path.join(profile, "virtualFolders.dat"), encoding="utf-8") as f:
                self.ignored |= {unquote(u) for u in re.findall(r"^uri=(.+)$", f.read(), re.M)}
        except OSError:
            pass
        self.me = {v.lower() for k, v in prefs.items() if re.fullmatch(r"mail\.identity\.\w+\.useremail", k)}

    def place(self, uri):
        """(account, folder path, kind) with kind 'inbox', 'sent', 'filed' or None."""
        scheme, _, rest = uri.partition("://")
        host, _, raw = rest.partition("/")
        path = mutf7(unquote(raw))
        low = path.lower()
        if low == "inbox":
            kind = "inbox"
        elif unquote(uri) in self.sent or low in SENT:
            kind = "sent"
        elif unquote(uri) in self.ignored or low in IGNORED or low in self.trash or low.split("/")[0] in self.trash:
            kind = None
        else:
            kind = "filed"
        return unquote(host), "Inbox" if kind == "inbox" else path, kind


def rule_domains():
    try:
        with open(os.environ.get("MALIMBE_RULES") or RULES, encoding="utf-8") as f:
            lines = re.findall(r"own domains?\s*:(.*)", f.read(), re.I)
    except OSError:
        return set()
    words = {w.strip(".,;").lower() for line in lines for w in line.split()}
    return {w for w in words if "." in w}


def load(profile):
    """{conversation id: {"subject", "messages": [...]}}"""
    source = os.path.join(profile, "global-messages-db.sqlite")
    if not os.path.exists(source):
        sys.exit("Thunderbird's search index is missing. Turn on Settings → General → Enable Global Search and "
                 "Indexer, then let Thunderbird finish indexing.")
    query = """SELECT m.conversationID, m.headerMessageID, m.date, f.folderURI, t.c1subject, t.c3author, t.c4recipients,
                      substr(t.c0body, 1, 600)
               FROM messages m JOIN folderLocations f ON f.id = m.folderID
               JOIN messagesText_content t ON t.docid = m.id
               WHERE m.deleted = 0 ORDER BY m.date"""
    # Thunderbird keeps the index locked, so read a private copy. A copy made while Thunderbird
    # was writing can be damaged: try again.
    for attempt in range(3):
        with tempfile.TemporaryDirectory(prefix="tbsort-") as tmp:
            for ext in ("", "-wal", "-journal"):
                if os.path.exists(source + ext):
                    shutil.copyfile(source + ext, os.path.join(tmp, "index.sqlite" + ext))
            db = sqlite3.connect(os.path.join(tmp, "index.sqlite"))
            try:
                rows = db.execute(query).fetchall()
                break
            except sqlite3.DatabaseError as e:
                error = e
            finally:
                db.close()
    else:
        sys.exit(f"Can't read Thunderbird's search index ({error}). Try again in a moment.")

    folders = Folders(profile)
    conversations = {}
    for conv, mid, date, uri, subject, author, recipients, body in rows:
        account, folder, kind = folders.place(uri)
        if not kind or not mid:
            continue
        # The same thread can exist in two accounts: treat them separately.
        c = conversations.setdefault((conv, account), {"id": conv, "account": account, "messages": []})
        c["messages"].append({"id": mid, "date": (date or 0) / 1e6, "folder": folder, "kind": kind,
                              "subject": (subject or "").strip(),
                              "author": (author or "").replace(" undefined", "").strip(), "text": body or "",
                              "people": set(re.findall(r"[\w.+-]+@[\w.-]+\w", f"{author} {recipients}".lower()))})
    return list(conversations.values()), folders.me


def outside(address, me):
    """What identifies an outside person's side: their domain, or the full address for public providers."""
    if address in OWN:
        return None
    domain = address.split("@")[1]
    if address in me or domain in OWN:
        return None
    return address if domain in PUBLIC else domain


def outsiders(c, me):
    """{side: number of messages}"""
    return Counter(s for m in c["messages"] for s in {outside(p, me) for p in m["people"]} - {None})


def describe(c, me):
    messages = c["messages"]
    people = Counter(p for m in messages for p in m["people"] if p not in me)
    places = Counter(m["folder"] for m in messages)
    filed = Counter(m["folder"] for m in messages if m["kind"] == "filed")
    top = filed.most_common()
    day = lambda t: datetime.fromtimestamp(t).strftime("%Y-%m-%d")
    return {
        "id": c["id"], "account": c["account"], "subject": messages[0]["subject"] or "(no subject)",
        "from": day(messages[0]["date"]), "until": day(messages[-1]["date"]),
        "folders": dict(places.most_common()),
        "largest_folder": top[0][0] if top and (len(top) == 1 or top[0][1] > top[1][1]) else None,
        "outside": dict(outsiders(c, me).most_common(6)),
        "people": [p for p, _ in people.most_common(6)],
    }


def is_split(c):
    places = {m["folder"] for m in c["messages"] if m["kind"] != "sent"}
    return len(places) > 1 and any(m["kind"] == "filed" for m in c["messages"])


def show(found, me, as_json):
    rows = sorted((describe(c, me) for c in found), key=lambda r: (r["account"], r["largest_folder"] or "", r["from"]))
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    for r in rows:
        print(f"[{r['id']}] {r['subject'][:100]}   ({r['from']} to {r['until']})")
        print("      " + ", ".join(f"{n} in {f}" for f, n in r["folders"].items())
              + ("" if r["largest_folder"] or not is_filed(r) else "   (evenly split)"))
        print("      outside: " + (", ".join(f"{d} ({n})" for d, n in r["outside"].items()) or "nobody"))
    print(f"({len(rows)} conversation{'s' if len(rows) != 1 else ''})", file=sys.stderr)


def is_filed(row):
    return any(f != "Inbox" for f in row["folders"])


def words(text):
    return [w.strip().lower() for w in (text or "").split(",") if w.strip()]


def cmd_find(conversations, a):
    people, subject = words(a.people), words(a.subject)
    if not (people or subject or a.folder):
        sys.exit("Give --people, --subject or --folder.")
    whole = [re.compile(rf"(?<!\w){re.escape(w)}(?!\w)") for w in subject]
    out = []
    for c in conversations:
        ms = c["messages"]
        if a.folder and not any(m["folder"].lower() == a.folder.lower() for m in ms):
            continue
        if (people or subject) and not (
                any(p in address for p in people for m in ms for address in m["people"])
                or any(w.search(m["subject"].lower()) for w in whole for m in ms)):
            continue
        out.append(c)
    return out


def cmd_show(conversations, me, ids):
    for wanted in ids:
        matches = [c for c in conversations if c["id"] == wanted]
        if not matches:
            sys.exit(f"No conversation {wanted}. The index may have changed: run splits or find again.")
        for c in matches:
            print(f"[{c['id']}] {c['messages'][0]['subject']}")
            for m in c["messages"]:
                day = datetime.fromtimestamp(m["date"]).strftime("%Y-%m-%d")
                print(f"  {day}  {m['folder']}  | {m['author'][:60]} | {m['subject'][:80]}")
                print("      " + " ".join(m["text"].split())[:240])
            sides = set(outsiders(c, me))
            for side in sorted(sides):
                others = Counter()
                for o in conversations:
                    if o is not c and side in outsiders(o, me):
                        others.update({m["folder"] for m in o["messages"] if m["kind"] != "sent"})
                print(f"  other conversations with {side}: "
                      + (", ".join(f"{n} in {f}" for f, n in others.most_common(5)) or "none"))


def cmd_folders(conversations, me):
    folders = {}
    for c in conversations:
        for f in {m["folder"] for m in c["messages"] if m["kind"] != "sent"}:
            folders.setdefault((c["account"], f), []).append(outsiders(c, me))
    for (account, f), found in sorted(folders.items()):
        sides = Counter(s for o in found for s in o)
        print(f"{f}   ({account}): {len(found)} conversations, {sum(not o for o in found)} with nobody from outside")
        print("      most often: " + (", ".join(f"{s} ({n})" for s, n in sides.most_common(6)) or "nobody"))


def cmd_plan(conversations, a):
    try:
        with open(a.decisions, encoding="utf-8") as f:
            decisions = json.load(f)
        wanted = [(int(d["id"]), d["to"].strip(), d) for d in decisions]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        sys.exit(f"Can't read the decisions ({type(e).__name__}: {e}). See --help for the format.")
    if len({i for i, _, _ in wanted}) != len(wanted):
        sys.exit("A conversation is listed twice in the decisions.")
    known = {m["folder"].lower() for c in conversations for m in c["messages"]} | {"inbox"}
    moves, used = [], set()
    for conv, to, d in wanted:
        matches = [c for c in conversations if c["id"] == conv]
        if not matches:
            sys.exit(f"No conversation {conv}. The index may have changed: run splits or find again.")
        only = {f.lower() for f in d.get("only_from") or []}
        messages = [m for c in matches for m in c["messages"]
                    if m["kind"] != "sent" and m["folder"].lower() != to.lower()
                    and (not only or m["folder"].lower() in only)]
        ids = [i for i in dict.fromkeys(m["id"] for m in messages) if i not in used]
        used.update(ids)
        title = matches[0]["messages"][0]["subject"]
        if not ids:
            print(f"[{conv}] nothing to move: {title[:80]}")
            continue
        moves.append({"to": to, "title": title, "why": d.get("why") or "", "ids": ids})
        origin = ", ".join(f"{n} from {f}" for f, n in Counter(m["folder"] for m in messages).most_common())
        print(f"[{conv}] to {to}: {origin} | {title[:80]}")
    new = sorted({m["to"] for m in moves if m["to"].lower() not in known})
    if new:
        print(f"Not found among folders with mail: {', '.join(new)}. An unknown folder is created on approval: "
              "check the spelling.")
    if not moves:
        sys.exit("Nothing to move.")
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump({"moves": moves}, f, ensure_ascii=False, indent=1)
    for to, n in Counter(m["to"] for m in moves).most_common():
        print(f"  {to}: {n} conversations, {sum(len(m['ids']) for m in moves if m['to'] == to)} messages")
    print(f"{len(moves)} conversations, {len(used)} messages: {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("splits"); s.add_argument("--json", action="store_true")
    s = sp.add_parser("find"); s.add_argument("--people"); s.add_argument("--subject"); s.add_argument("--folder")
    s.add_argument("--json", action="store_true")
    s = sp.add_parser("show"); s.add_argument("ids", type=int, nargs="+")
    sp.add_parser("folders")
    s = sp.add_parser("plan"); s.add_argument("decisions"); s.add_argument("--out", required=True)
    a = ap.parse_args()
    conversations, me = load(find_profile())
    OWN.update({m.split("@")[1] for m in me} - PUBLIC, rule_domains())
    if a.cmd == "show":
        cmd_show(conversations, me, a.ids)
    elif a.cmd == "folders":
        cmd_folders(conversations, me)
    elif a.cmd == "plan":
        cmd_plan(conversations, a)
    else:
        show([c for c in conversations if is_split(c)] if a.cmd == "splits" else cmd_find(conversations, a), me, a.json)


if __name__ == "__main__":
    main()
