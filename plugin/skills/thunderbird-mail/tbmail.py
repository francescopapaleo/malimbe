#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Read-only search over Thunderbird's local mail store (mbox files).

Never writes to the Thunderbird profile. Keeps its own index in
its cache folder (~/Library/Caches/malimbe on macOS, ~/.cache/malimbe on Linux),
updated incrementally before each command.

Commands:
  folders                         list indexed folders and message counts
  index [--rebuild]               update (or rebuild) the index
  search [QUERY] [filters]        full-text search (FTS5 syntax: words, "phrase", OR, NOT, prefix*)
  show ID [--max-chars N] [--headers]
  thread ID                       every indexed message of the conversation
  save ID --out DIR [--name SUBSTR]   save attachments of a message to DIR
"""
import argparse, base64, configparser, hashlib, html, json, mmap, os, re, sqlite3, sys, time
from datetime import datetime, timezone
from email import message_from_bytes
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime, getaddresses
from html.parser import HTMLParser

def cache_dir():
    if os.environ.get("MALIMBE_CACHE"):
        return os.path.expanduser(os.environ["MALIMBE_CACHE"])
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/malimbe")
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "malimbe")

TB_ROOTS = [os.path.expanduser(p) for p in (
    ["~/Library/Thunderbird"] if sys.platform == "darwin" else
    ["~/.thunderbird", "~/snap/thunderbird/common/.thunderbird", "~/.var/app/org.mozilla.Thunderbird/.thunderbird"])]
CACHE = cache_dir()
DB_PATH = os.path.join(CACHE, "index.sqlite")
BODY_LIMIT = 60000
SEP = re.compile(rb"(?:\A|\n)From - ")


# ---------------------------------------------------------------- profile / folders
def find_profile():
    env = os.environ.get("MALIMBE_PROFILE")
    if env:
        return os.path.expanduser(env)
    cands = []
    for root in TB_ROOTS:
        ini = os.path.join(root, "profiles.ini")
        if os.path.exists(ini):
            cp = configparser.ConfigParser()
            cp.read(ini)
            for sec in cp.sections():
                if sec.startswith("Install") and cp[sec].get("Default"):
                    p = cp[sec]["Default"]
                    cands.insert(0, p if os.path.isabs(p) else os.path.join(root, p))
                elif sec.startswith("Profile") and cp[sec].get("Path"):
                    p = cp[sec]["Path"]
                    rel = cp[sec].get("IsRelative", "1") == "1"
                    cands.append(os.path.join(root, p) if rel else p)
        prof_dir = os.path.join(root, "Profiles")
        if os.path.isdir(prof_dir):
            cands += [os.path.join(prof_dir, d) for d in sorted(os.listdir(prof_dir))]
    for c in cands:
        if os.path.isdir(os.path.join(c, "ImapMail")) or os.path.isdir(os.path.join(c, "Mail")):
            return c
    sys.exit("No Thunderbird profile with mail found (set MALIMBE_PROFILE to the profile folder).")


def mutf7(s):
    def dec(m):
        b = m.group(1)
        if not b:
            return "&"
        b = b.replace(",", "/")
        return base64.b64decode(b + "=" * (-len(b) % 4)).decode("utf-16-be", "replace")
    return re.sub(r"&([^-]*)-", dec, s)


def list_mboxes(profile):
    out = []
    for top in ("ImapMail", "Mail"):
        base = os.path.join(profile, top)
        if not os.path.isdir(base):
            continue
        for account in sorted(os.listdir(base)):
            adir = os.path.join(base, account)
            if not os.path.isdir(adir):
                continue
            for root, dirs, files in os.walk(adir):
                for f in files:
                    if "." in f and f.rsplit(".", 1)[1] in ("msf", "dat", "json", "sqlite", "html", "bak"):
                        continue
                    p = os.path.join(root, f)
                    if not os.path.exists(p + ".msf"):
                        continue
                    rel = os.path.relpath(p, adir).replace(".sbd" + os.sep, "/")
                    out.append((p, account, mutf7(rel)))
    return out


# ---------------------------------------------------------------- parsing
def hdr(msg, name):
    v = msg.get(name)
    if v is None:
        return ""
    try:
        return str(make_header(decode_header(str(v)))).strip()
    except Exception:
        return str(v).strip()


class _Strip(HTMLParser):
    BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, a):
        if tag in ("script", "style", "head"):
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self.skip:
            self.skip -= 1

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def html_to_text(h):
    p = _Strip()
    try:
        p.feed(h)
    except Exception:
        return re.sub(r"<[^>]+>", " ", h)
    t = "".join(p.out)
    t = re.sub(r"[ \t\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n\n", t).strip()


def decode_part(part):
    payload = part.get_payload(decode=True) or b""
    cs = part.get_content_charset() or "utf-8"
    try:
        return payload.decode(cs, "replace")
    except LookupError:
        return payload.decode("utf-8", "replace")


def part_filename(part):
    fn = part.get_filename()
    if not fn:
        return None
    try:
        return str(make_header(decode_header(fn)))
    except Exception:
        return fn


def extract(msg):
    plain, htm, atts = [], [], []
    for part in msg.walk():
        if part.is_multipart():
            continue
        ctype = part.get_content_type()
        fn = part_filename(part)
        disp = (part.get("Content-Disposition") or "").lower()
        if fn or disp.startswith("attachment"):
            atts.append(fn or f"unnamed.{ctype.split('/')[-1]}")
            continue
        if ctype == "text/plain":
            plain.append(decode_part(part))
        elif ctype == "text/html":
            htm.append(decode_part(part))
    body = "\n".join(plain) if plain else html_to_text("\n".join(htm))
    return body.strip(), atts


def parse_date(msg, fallback=0):
    try:
        d = parsedate_to_datetime(msg.get("Date"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return int(d.timestamp())
    except Exception:
        return fallback


def is_expunged(raw_head):
    m = re.search(rb"(?:\A|\n)X-Mozilla-Status: ([0-9a-fA-F]{4})", raw_head)
    return bool(m and int(m.group(1), 16) & 0x0008)


# ---------------------------------------------------------------- index
def db():
    os.makedirs(CACHE, exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS folders(path TEXT PRIMARY KEY, account TEXT, name TEXT, size INTEGER,
        head TEXT, last_start INTEGER, count INTEGER DEFAULT 0, updated INTEGER);
    CREATE TABLE IF NOT EXISTS msgs(id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT, folder TEXT, account TEXT,
        offset INTEGER, length INTEGER, message_id TEXT, in_reply_to TEXT, refs TEXT, date INTEGER,
        from_ TEXT, to_ TEXT, cc TEXT, subject TEXT, attachments TEXT, preview TEXT);
    CREATE INDEX IF NOT EXISTS msgs_path ON msgs(path, offset);
    CREATE INDEX IF NOT EXISTS msgs_date ON msgs(date);
    CREATE INDEX IF NOT EXISTS msgs_mid ON msgs(message_id);
    CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(subject, from_, to_, body, attachments,
        content='', contentless_delete=1, tokenize='unicode61 remove_diacritics 2');
    """)
    return c


def head_hash(path, size):
    """Tells whether the start of a file changed. size: the size of the file when it was indexed."""
    with open(path, "rb") as f:
        return hashlib.sha1(f.read(min(size, 4096))).hexdigest()


def delete_from(c, path, offset=0):
    ids = [r[0] for r in c.execute("SELECT id FROM msgs WHERE path=? AND offset>=?", (path, offset))]
    for i in range(0, len(ids), 500):
        chunk = ids[i:i + 500]
        q = ",".join("?" * len(chunk))
        c.execute(f"DELETE FROM fts WHERE rowid IN ({q})", chunk)
        c.execute(f"DELETE FROM msgs WHERE id IN ({q})", chunk)


def index_folder(c, path, account, name, verbose=False):
    size = os.path.getsize(path)
    row = c.execute("SELECT size, head, last_start FROM folders WHERE path=?", (path,)).fetchone()
    if size == 0:
        delete_from(c, path)
        c.execute("REPLACE INTO folders VALUES(?,?,?,?,?,?,?,?)", (path, account, name, 0, "", 0, 0, int(time.time())))
        return 0
    hh = head_hash(path, size)
    start = 0
    if row:
        old_size, old_head, last_start = row
        if old_size == size and old_head == hh:
            return 0
        ok = size >= old_size and old_head == head_hash(path, old_size)
        if ok:
            with open(path, "rb") as f:
                f.seek(last_start)
                ok = f.read(7) == b"From - "
        start = last_start if ok else 0
    # A message keeps its id when it is indexed again, and an id is never given to another message.
    ids = dict(c.execute("SELECT message_id, id FROM msgs WHERE path=? AND offset>=? AND message_id<>''", (path, start)))
    delete_from(c, path, start)
    added, last = 0, start
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as mm:
        starts = [m.start() + (0 if mm[m.start():m.start() + 1] == b"F" else 1) for m in SEP.finditer(mm, start)]
        if not starts or starts[0] != start:
            starts.insert(0, start)
        starts.append(size)
        for i in range(len(starts) - 1):
            s, e = starts[i], starts[i + 1]
            last = s
            raw = mm[s:e]
            nl = raw.find(b"\n")
            raw_msg = raw[nl + 1:]
            if is_expunged(raw_msg[:2048]):
                continue
            try:
                msg = message_from_bytes(raw_msg)
                body, atts = extract(msg)
            except Exception:
                continue
            refs = hdr(msg, "References")
            vals = (path, name, account, s, e - s, hdr(msg, "Message-ID"), hdr(msg, "In-Reply-To"), refs,
                    parse_date(msg), hdr(msg, "From"), hdr(msg, "To"), hdr(msg, "Cc"), hdr(msg, "Subject"),
                    "\n".join(atts), re.sub(r"[\s\u034f\u200b-\u200d\u00ad\ufeff]+", " ", body[:400]).strip()[:300])
            cur = c.execute("INSERT INTO msgs(id,path,folder,account,offset,length,message_id,in_reply_to,refs,date,"
                            "from_,to_,cc,subject,attachments,preview) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            (ids.pop(vals[5], None), *vals))
            c.execute("INSERT INTO fts(rowid,subject,from_,to_,body,attachments) VALUES(?,?,?,?,?,?)",
                      (cur.lastrowid, vals[12], vals[9], vals[10] + " " + vals[11], body[:BODY_LIMIT], vals[13]))
            added += 1
            if added % 1000 == 0:
                c.commit()
                if verbose:
                    print(f"  {name}: {added} messages…", file=sys.stderr)
    count = c.execute("SELECT count(*) FROM msgs WHERE path=?", (path,)).fetchone()[0]
    c.execute("REPLACE INTO folders VALUES(?,?,?,?,?,?,?,?)", (path, account, name, size, hh, last, count, int(time.time())))
    c.commit()
    return added


def update(c, verbose=False):
    profile = find_profile()
    boxes = list_mboxes(profile)
    present = {p for p, _, _ in boxes}
    for (p,) in c.execute("SELECT path FROM folders").fetchall():
        if p not in present:
            delete_from(c, p)
            c.execute("DELETE FROM folders WHERE path=?", (p,))
    total = 0
    for p, account, name in boxes:
        n = index_folder(c, p, account, name, verbose)
        if n and verbose:
            print(f"indexed {n} new messages in {account}/{name}", file=sys.stderr)
        total += n
    c.commit()
    return total


# ---------------------------------------------------------------- output helpers
def fmt_date(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else "????-??-?? ??:??"


def short_addr(s, n=2):
    addrs = getaddresses([s])
    names = [(nm or em) for nm, em in addrs if nm or em]
    out = ", ".join(names[:n])
    return out + (f" +{len(names) - n}" if len(names) > n else "")


def row_dict(r):
    keys = ("id", "date", "folder", "from", "to", "cc", "subject", "attachments", "preview")
    d = dict(zip(keys, r))
    d["date"] = fmt_date(d["date"])
    d["attachments"] = [a for a in (d["attachments"] or "").split("\n") if a]
    return d


def print_rows(rows, as_json):
    if as_json:
        print(json.dumps([row_dict(r) for r in rows], ensure_ascii=False, indent=1))
        return
    for r in rows:
        d = row_dict(r)
        att = f"  📎{len(d['attachments'])}" if d["attachments"] else ""
        print(f"[{d['id']}] {d['date']}  {d['folder']}  From: {short_addr(d['from'], 1)}  To: {short_addr(d['to'])}{att}")
        print(f"      {d['subject']}")
        print(f"      {d['preview'][:160]}")
    print(f"({len(rows)} result{'s' if len(rows) != 1 else ''})", file=sys.stderr)


def to_ts(s, end=False):
    d = datetime.strptime(s, "%Y-%m-%d")
    return int(d.timestamp()) + (86400 if end else 0)


def fts_query(q):
    # pass through FTS5 syntax if it looks intentional, else quote each token (handles @ . - etc.)
    if re.search(r'"|\bOR\b|\bAND\b|\bNOT\b|\*|NEAR\(', q):
        return q
    toks = [t for t in re.split(r"\s+", q.strip()) if t]
    return " ".join('"' + t.replace('"', '""') + '"' for t in toks)


# ---------------------------------------------------------------- commands
COLS = "m.id, m.date, m.folder, m.from_, m.to_, m.cc, m.subject, m.attachments, m.preview"


def cmd_search(c, a):
    where, params, join = [], [], ""
    order = "m.date DESC"
    if a.query:
        join = "JOIN fts ON fts.rowid = m.id"
        where.append("fts MATCH ?")
        params.append(fts_query(a.query))
        if a.sort == "relevance":
            order = "bm25(fts, 5.0, 3.0, 2.0, 1.0, 2.0)"
    for col, val in (("m.from_", a.from_), ("m.subject", a.subject), ("m.folder", a.folder)):
        if val:
            where.append(f"{col} LIKE ?")
            params.append(f"%{val}%")
    if a.to:
        where.append("(m.to_ LIKE ? OR m.cc LIKE ?)")
        params += [f"%{a.to}%"] * 2
    if a.since:
        where.append("m.date >= ?"); params.append(to_ts(a.since))
    if a.until:
        where.append("m.date < ?"); params.append(to_ts(a.until, end=True))
    if a.attachment:
        where.append("m.attachments <> ''")
    sql = f"SELECT {COLS} FROM msgs m {join} {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY {order} LIMIT ?"
    try:
        rows = c.execute(sql, params + [a.limit]).fetchall()
    except sqlite3.OperationalError as e:
        sys.exit(f"Query error: {e}")
    print_rows(rows, a.json)


def load_message(c, mid_row):
    r = c.execute("SELECT path, offset, length, message_id FROM msgs WHERE id=?", (mid_row,)).fetchone()
    if not r:
        sys.exit(f"No message with id {mid_row}")
    path, off, ln, message_id = r
    with open(path, "rb") as f:
        f.seek(off)
        raw = f.read(ln)
    if not raw.startswith(b"From - "):
        sys.exit("The mail file changed since indexing; run `index` and search again.")
    return message_from_bytes(raw[raw.find(b"\n") + 1:])


def cmd_show(c, a):
    msg = load_message(c, a.id)
    folder = c.execute("SELECT account || '/' || folder FROM msgs WHERE id=?", (a.id,)).fetchone()[0]
    body, atts = extract(msg)
    print(f"Folder:  {folder}")
    for h in ("Date", "From", "To", "Cc", "Reply-To", "Subject", "Message-ID"):
        v = hdr(msg, h)
        if v:
            print(f"{h + ':':9}{v}")
    if a.headers:
        for k in ("In-Reply-To", "References"):
            v = hdr(msg, k)
            if v:
                print(f"{k}: {v}")
    if atts:
        print("Attachments: " + " | ".join(atts))
    print("-" * 60)
    print(body[:a.max_chars] + ("\n[… truncated]" if len(body) > a.max_chars else ""))


def cmd_thread(c, a):
    r = c.execute("SELECT message_id, in_reply_to, refs FROM msgs WHERE id=?", (a.id,)).fetchone()
    if not r:
        sys.exit(f"No message with id {a.id}")
    mid, irt, refs = r
    ids = re.findall(r"<[^>]+>", refs or "") or re.findall(r"<[^>]+>", irt or "")
    root = ids[0] if ids else mid
    rows = c.execute(f"SELECT {COLS} FROM msgs m WHERE m.message_id=? OR m.refs LIKE ? OR m.in_reply_to=? "
                     "ORDER BY m.date", (root, f"%{root}%", root)).fetchall()
    print_rows(rows, a.json)


def cmd_save(c, a):
    msg = load_message(c, a.id)
    os.makedirs(a.out, exist_ok=True)
    n = 0
    for part in msg.walk():
        if part.is_multipart():
            continue
        fn = part_filename(part)
        if not fn or (a.name and a.name.lower() not in fn.lower()):
            continue
        safe = re.sub(r"[/\\:\x00]", "_", fn).lstrip(".") or "attachment"
        dest = os.path.join(a.out, safe)
        with open(dest, "wb") as f:
            f.write(part.get_payload(decode=True) or b"")
        print(dest)
        n += 1
    if not n:
        print("No matching attachment.", file=sys.stderr)


def cmd_folders(c, a):
    for acc, name, cnt, size in c.execute("SELECT account, name, count, size FROM folders ORDER BY account, name"):
        print(f"{cnt:7d}  {size / 1e6:9.1f} MB  {acc}/{name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-update", action="store_true", help="skip the incremental index update")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("search")
    s.add_argument("query", nargs="?")
    s.add_argument("--from", dest="from_")
    s.add_argument("--to", help="matches To or Cc")
    s.add_argument("--subject")
    s.add_argument("--folder")
    s.add_argument("--since", help="YYYY-MM-DD")
    s.add_argument("--until", help="YYYY-MM-DD (inclusive)")
    s.add_argument("--attachment", action="store_true", help="only messages with attachments")
    s.add_argument("--sort", choices=("date", "relevance"), default="date")
    s.add_argument("--limit", type=int, default=20)
    s.add_argument("--json", action="store_true")
    s = sp.add_parser("show"); s.add_argument("id", type=int)
    s.add_argument("--max-chars", type=int, default=20000); s.add_argument("--headers", action="store_true")
    s = sp.add_parser("thread"); s.add_argument("id", type=int); s.add_argument("--json", action="store_true")
    s = sp.add_parser("save"); s.add_argument("id", type=int); s.add_argument("--out", required=True); s.add_argument("--name")
    sp.add_parser("folders")
    s = sp.add_parser("index"); s.add_argument("--rebuild", action="store_true")
    a = ap.parse_args()

    if a.cmd == "index" and a.rebuild and os.path.exists(DB_PATH):
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(DB_PATH + ext):
                os.remove(DB_PATH + ext)
    c = db()
    if a.cmd == "index" or not a.no_update:
        t = time.time()
        n = update(c, verbose=(a.cmd == "index"))
        if a.cmd == "index":
            print(f"{n} new messages indexed in {time.time() - t:.1f}s")
            return
    {"search": cmd_search, "show": cmd_show, "thread": cmd_thread, "save": cmd_save, "folders": cmd_folders}[a.cmd](c, a)


if __name__ == "__main__":
    main()
