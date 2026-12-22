#!/usr/bin/env python3
"""Notes widget backend for ~/notes/*.md.

  list               all files + open tasks, JSON
  show ID            one file rendered to blocks, JSON
  toggle ID LINE KEY flip a checkbox (KEY guards against the file having changed)
  add ID             append the task read from stdin ("todo" -> ~/notes/todo.md)

Files are addressed by a hash ID so names never reach the shell.
"""
import glob
import hashlib
import html
import json
import os
import re
import sys

DIR = os.environ.get("NOTES_DIR") or os.path.expanduser("~/notes")
KICK = os.path.expanduser("~/.cache/eww/notes.kick")
TASK = re.compile(r"^(\s*[-*+]\s+\[)([ xX])(\]\s+)(.*)$")


def key(s):
    return hashlib.sha1(s.encode()).hexdigest()[:10]


def files():
    fs = glob.glob(os.path.join(DIR, "*.md"))
    return sorted(fs, key=os.path.getmtime, reverse=True)


def lines(path):
    with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
        return f.read().split("\n")


def clean(s):
    return s.encode("utf-8", "replace").decode()


def title(path):
    return clean(os.path.basename(path)[:-3])


def find(ident):
    for f in files():
        if key(os.path.basename(f)) == ident:
            return f
    sys.exit("note not found")


def write(path, ls):
    tmp = path + ".tmp~"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="") as f:
        f.write("\n".join(ls))
    os.chmod(tmp, os.stat(path).st_mode if os.path.exists(path) else 0o644)
    os.replace(tmp, os.path.realpath(path))


def plain(s):
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return clean(re.sub(r"(\*\*|__|`|~~)", "", s))


def inline(s):
    """Inline markdown -> Pango markup."""
    out = []
    for i, part in enumerate(re.split(r"`([^`]+)`", clean(s))):
        if i % 2:
            out.append(f'<span font_family="JetBrains Mono" foreground="#fab387">{html.escape(part)}</span>')
            continue
        t = html.escape(part)
        t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r'<span foreground="#89b4fa" underline="single">\1</span>', t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        t = re.sub(r"(?<![\w*])\*([^*\s][^*]*)\*(?![\w*])", r"<i>\1</i>", t)
        t = re.sub(r"~~([^~]+)~~", r"<s>\1</s>", t)
        out.append(t)
    return "".join(out)


def task(path, i, line, m):
    return {"file": key(os.path.basename(path)), "name": title(path), "line": i, "key": key(line),
            "done": m.group(2) != " "}


def cmd_list():
    fs, tasks = [], []
    for p in files():
        n = 0
        fence = False
        for i, l in enumerate(lines(p)):
            if l.lstrip().startswith("```"):
                fence = not fence
            m = None if fence else TASK.match(l.rstrip("\r"))
            if m and m.group(2) == " ":
                n += 1
                tasks.append({**task(p, i, l, m), "text": plain(m.group(4))})
        fs.append({"id": key(os.path.basename(p)), "name": title(p), "open": n})
    return {"files": fs, "tasks": tasks[:30], "open": len(tasks)}


def cmd_show(ident):
    p = find(ident)
    blocks, code = [], None

    def add(kind, markup, indent=0, **kw):
        blocks.append({"kind": kind, "markup": markup, "indent": indent,
                       "line": 0, "key": "", "done": False, **kw})

    for i, raw in enumerate(lines(p)):
        l = raw.rstrip("\r")
        s = l.strip()
        if s.startswith("```"):
            if code is None:
                code = []
            else:
                add("code", html.escape(clean("\n".join(code))))
                code = None
            continue
        if code is not None:
            code.append(l)
            continue
        if not s:
            continue
        ind = min(4, (len(l) - len(l.lstrip())) // 2) * 18
        if m := TASK.match(l):
            t = task(p, i, raw, m)
            add("task", inline(m.group(4)), ind, line=i, key=t["key"], done=t["done"])
        elif m := re.match(r"(#{1,6})\s+(.*)", s):
            add("h" + str(min(3, len(m.group(1)))), inline(m.group(2)))
        elif re.fullmatch(r"([-*_]\s*){3,}", s):
            add("hr", "")
        elif m := re.match(r"[-*+]\s+(.*)", s):
            add("li", inline(m.group(1)), ind)
        elif m := re.match(r"(\d+[.)])\s+(.*)", s):
            add("p", f"<b>{m.group(1)}</b> {inline(m.group(2))}", ind)
        elif s.startswith(">"):
            add("quote", inline(s.lstrip("> ")))
        else:
            add("p", inline(s))
    if code:
        add("code", html.escape(clean("\n".join(code))))
    return {"id": ident, "name": title(p), "blocks": blocks}


def cmd_toggle(ident, line, k):
    p = find(ident)
    ls, i = lines(p), int(line)
    if i < len(ls) and key(ls[i]) == k and (m := TASK.match(ls[i])):
        a, mark, c, d = m.groups()
        ls[i] = a + ("x" if mark == " " else " ") + c + d
        write(p, ls)
    kick()


def cmd_add(ident):
    text = " ".join(sys.stdin.read().split())
    if not text:
        return
    os.makedirs(DIR, exist_ok=True)
    p = os.path.join(DIR, "todo.md") if ident == "todo" else find(ident)
    ls = lines(p) if os.path.exists(p) else ["# Задачи", ""]
    while ls and not ls[-1].strip():
        ls.pop()
    if ls and ls[-1].startswith("#"):
        ls.append("")
    write(p, ls + ["- [ ] " + text, ""])
    kick()


def kick():
    os.makedirs(os.path.dirname(KICK), exist_ok=True)
    with open(KICK, "a"):
        os.utime(KICK)


if __name__ == "__main__":
    cmd, args = (sys.argv[1:2] or ["list"])[0], sys.argv[2:]
    res = {"list": cmd_list, "show": cmd_show, "toggle": cmd_toggle, "add": cmd_add}[cmd](*args)
    if res is not None:
        print(json.dumps(res, ensure_ascii=False))
