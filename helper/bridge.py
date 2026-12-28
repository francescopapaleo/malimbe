#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Native-messaging helper for the Malimbe Thunderbird add-on.

Thunderbird starts this program when the add-on loads and talks to it over
stdin/stdout. The program also listens on a private Unix socket
(bridge.sock in the Malimbe cache folder, mode 0600) where `tbdraft.py` sends one
JSON request per connection; the request is forwarded to the add-on and the
answer is written back. When Thunderbird quits, stdin closes and this exits.
"""
import itertools, json, os, socket, struct, sys, threading, time

def cache_dir():
    if os.environ.get("MALIMBE_CACHE"):
        return os.path.expanduser(os.environ["MALIMBE_CACHE"])
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/malimbe")
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "malimbe")

SOCK_DIR = cache_dir()
SOCK = os.path.join(SOCK_DIR, "bridge.sock")
LOG = os.path.join(SOCK_DIR, "bridge.log")

pending = {}
pending_lock = threading.Lock()
out_lock = threading.Lock()
ids = itertools.count(1)


def log(*a):
    try:
        with open(LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + " ".join(map(str, a)) + "\n")
    except OSError:
        pass


def send(obj):
    data = json.dumps(obj).encode()
    with out_lock:
        sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
        sys.stdout.buffer.flush()


def cleanup():
    try:
        os.unlink(SOCK)
    except OSError:
        pass


def reader():
    while True:
        head = sys.stdin.buffer.read(4)
        if len(head) < 4:
            break
        (n,) = struct.unpack("<I", head)
        try:
            msg = json.loads(sys.stdin.buffer.read(n))
        except ValueError:
            continue
        with pending_lock:
            slot = pending.get(msg.get("id"))
        if slot:
            slot["res"] = msg
            slot["ev"].set()
    log("Thunderbird closed the connection; exiting")
    cleanup()
    os._exit(0)


def handle(conn):
    with conn:
        try:
            line = conn.makefile("rb").readline(2_000_000)
            req = json.loads(line)
            cmd = req["cmd"]
        except Exception as e:
            conn.sendall(json.dumps({"ok": False, "error": f"bad request: {e}"}).encode() + b"\n")
            return
        rid = next(ids)
        slot = {"ev": threading.Event()}
        with pending_lock:
            pending[rid] = slot
        try:
            send({"id": rid, "cmd": cmd, "args": req.get("args", {})})
            got = slot["ev"].wait(float(req.get("timeout", 60)))
        finally:
            with pending_lock:
                pending.pop(rid, None)
        res = slot.get("res") if got else {"ok": False, "error": "timed out waiting for Thunderbird"}
        log(cmd, "ok" if res.get("ok") else f"error: {res.get('error')}")
        conn.sendall(json.dumps(res).encode() + b"\n")


def main():
    os.makedirs(SOCK_DIR, mode=0o700, exist_ok=True)
    cleanup()
    old = os.umask(0o177)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK)
    os.umask(old)
    os.chmod(SOCK, 0o600)
    srv.listen(8)
    log("helper started, pid", os.getpid())
    threading.Thread(target=reader, daemon=True).start()
    send({"type": "hello"})
    while True:
        conn, _ = srv.accept()
        threading.Thread(target=handle, args=(conn,), daemon=True).start()


if __name__ == "__main__":
    main()
