#!/usr/bin/env python3
"""Proton Mail (through the local Proton Mail Bridge) for Waybar and the eww desktop card.

  mail.py setup    ask for the Bridge login once and keep it in the system keyring
  mail.py waybar   fetch, update the cache, print the Waybar module
  mail.py open ID TIME   open one message in the browser
  mail.py open            open the newest unread message, or the inbox
  mail.py listen   print the cache on every change (eww deflisten)

Read-only: the inbox is opened with EXAMINE and bodies are never downloaded.
Senders and subjects are cached in $XDG_RUNTIME_DIR, i.e. in memory, not on disk.
"""
import getpass
import hashlib
import imaplib
import json
import os
import re
import ssl
import subprocess
import sys
import time
from datetime import datetime, timedelta
from email import message_from_bytes, policy
from email.utils import parseaddr, parsedate_to_datetime

HOST = "127.0.0.1"
PORT = int(os.environ.get("MAIL_PORT", "1143"))
KEY = ["service", os.environ.get("MAIL_KEY", "eww-proton-bridge")]
CACHE = os.path.join(os.environ["XDG_RUNTIME_DIR"], os.environ.get("MAIL_CACHE", "eww-mail.json"))
SHOW = 6
WEB = "https://mail.proton.me/u/0/"
EMPTY = {"ok": False, "unread": 0, "items": [], "error": "загрузка…", "updated": ""}


SAFE_ID = re.compile(r"[A-Za-z0-9_-]{20,200}={0,2}")   # ends up in a shell command


class Problem(Exception):
    """Something to tell the user in plain words."""


def connect(user, password, cert=None):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE   # Bridge is self-signed: compared with the pinned one below
    try:
        m = imaplib.IMAP4(HOST, PORT, timeout=15)
    except OSError:
        raise Problem("Proton Bridge не запущен")
    try:
        m.starttls(ctx)
        seen = hashlib.sha256(m.sock.getpeercert(True)).hexdigest()
        if cert and cert != seen:
            raise Problem("Сертификат Bridge сменился: запусти mail.py setup")
        try:
            # LOGIN with literals would be needed for non-ASCII; Bridge passwords are ASCII
            m.login(user, password)
        except imaplib.IMAP4.error:
            raise Problem("Bridge не принял логин или пароль: запусти mail.py setup")
    except BaseException:
        m.shutdown()
        raise
    return m, seen


def secret():
    p = subprocess.run(["secret-tool", "lookup", *KEY], capture_output=True, text=True, timeout=20)
    try:
        return json.loads(p.stdout)
    except ValueError:
        raise Problem("Не настроено: запусти mail.py setup")


def when(value):
    try:
        d = parsedate_to_datetime(value).astimezone()
    except (TypeError, ValueError):
        return ""
    days = (datetime.now().date() - d.date()).days
    return f"{d:%H:%M}" if days <= 0 else "вчера" if days == 1 else f"{d:%d.%m}" if days < 300 else f"{d:%d.%m.%y}"


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def newest(m):
    """{number: time} of the latest messages, newest first: Bridge numbers them in sync order."""
    since = datetime.now() - timedelta(days=60)
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()   # not locale dependent
    ids = m.search(None, f"SINCE {since.day}-{months[since.month - 1]}-{since.year}")[1][0].split()
    if len(ids) < SHOW:
        ids = m.search(None, "ALL")[1][0].split()
    if not ids:
        return {}
    dated = []
    for r in m.fetch(b",".join(ids).decode(), "(INTERNALDATE)")[1]:
        t = r and imaplib.Internaldate2tuple(r)
        if t:
            dated.append((time.mktime(t), int(r.split()[0])))
    return {n: int(t) for t, n in sorted(dated, reverse=True)[:SHOW]}


def fetch():
    s = secret()
    m, _ = connect(s["user"], s["password"], s["cert"])
    try:
        ok, data = m.select("INBOX", readonly=True)
        if ok != "OK":
            raise Problem("Bridge ещё синхронизирует почту")
        total = int(data[0])
        unread = len(m.search(None, "UNSEEN")[1][0].split())
        items = []
        latest = newest(m) if total else {}
        if latest:
            _, rows = m.fetch(",".join(map(str, latest)),
                              "(FLAGS BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE X-PM-INTERNAL-ID)])")
            # flags may come before or after the header literal, so glue each message together
            msgs = []
            for r in rows:
                if isinstance(r, tuple):
                    msgs.append([r[0], r[1]])
                elif r and msgs:
                    msgs[-1][0] += r
            for meta, head in msgs:
                h = message_from_bytes(head, policy=policy.default)
                name, addr = parseaddr(clean(h["From"]))
                n = int(meta.split()[0])
                pm_id = clean(h["X-Pm-Internal-Id"])
                items.append({"n": n, "id": pm_id if SAFE_ID.fullmatch(pm_id) else "", "t": latest.get(n, 0), "from": name or addr or "Без отправителя",
                              "subject": clean(h["Subject"]) or "(без темы)",
                              "time": when(h["Date"]), "new": b"\\Seen" not in meta})
        order = list(latest)
        items.sort(key=lambda i: order.index(i["n"]))
        return {"ok": True, "unread": unread, "items": items, "error": "", "updated": f"{datetime.now():%H:%M}"}
    finally:
        try:
            m.logout()
        except (OSError, imaplib.IMAP4.error):
            pass


def cached():
    try:
        with open(CACHE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return dict(EMPTY)


def refresh():
    try:
        data = fetch()
    except Problem as e:
        data = {**cached(), "ok": False, "error": str(e)}
    except (OSError, imaplib.IMAP4.error, subprocess.SubprocessError, ValueError):
        data = {**cached(), "ok": False, "error": "Bridge не отвечает"}
    fd = os.open(CACHE + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(CACHE + ".tmp", CACHE)
    return data


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def waybar():
    d = refresh()
    if not d["ok"]:
        print(json.dumps({"text": "󰇮", "class": "off", "tooltip": esc("Proton Mail: " + d["error"])}, ensure_ascii=False))
        return
    n = d["unread"]
    lines = [f"Proton Mail: непрочитанных {n}"] + [f"{i['from']}: {i['subject']}"[:70] for i in d["items"] if i["new"]]
    print(json.dumps({"text": f"󰇮 {n}" if n else "󰇮", "class": "new" if n else "none",
                      "tooltip": esc("\n".join(lines))}, ensure_ascii=False))


def listen():
    last = None
    while True:
        try:
            now = os.stat(CACHE).st_mtime_ns
        except OSError:
            now = 0
        if now != last:
            last = now
            print(json.dumps(cached(), ensure_ascii=False), flush=True)
        time.sleep(1)


def open_message(pm_id="", t="0"):
    """Links normally need a conversation id, which Bridge does not expose. In a search
    Proton lists single messages, so search the minute it arrived and select it by its own id."""
    if not pm_id:
        new = next((i for i in cached()["items"] if i["new"]), {})
        pm_id, t = new.get("id", ""), str(new.get("t", 0))
    url = WEB + "inbox"
    if SAFE_ID.fullmatch(pm_id) and t.isdigit() and int(t):
        url = f"{WEB}all-mail/{pm_id}#begin={int(t) - 60}&end={int(t) + 60}"
    subprocess.run(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def setup():
    print("Открой Proton Mail Bridge → свой аккаунт → Mailbox details (IMAP).")
    print("Нужны Username и Password оттуда, а не пароль от Proton.\n")
    user = input("Username: ").strip()
    password = getpass.getpass("Password (не отображается): ").strip()
    m, cert = connect(user, password)
    m.logout()
    subprocess.run(["secret-tool", "store", "--label=Proton Bridge (eww mail widget)", *KEY],
                   input=json.dumps({"user": user, "password": password, "cert": cert}), text=True, check=True)
    print("\nПодключение работает, логин сохранён в хранилище паролей.")
    d = refresh()
    print(d["error"] or f"Непрочитанных: {d['unread']}")
    subprocess.run(["pkill", "-RTMIN+9", "waybar"])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if cmd == "open":
            sys.exit(open_message(*sys.argv[2:4]))
        {"setup": setup, "waybar": waybar, "listen": listen}[cmd]()
    except KeyError:
        sys.exit(__doc__)
    except Problem as e:
        sys.exit(str(e))
    except (KeyboardInterrupt, BrokenPipeError):
        pass
