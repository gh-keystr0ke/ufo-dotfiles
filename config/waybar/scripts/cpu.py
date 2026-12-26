#!/usr/bin/env python3
"""CPU load for Waybar, with the programs that use it most in the tooltip.

Percentages are shares of the whole CPU, like the number in the bar. All processes of one
program count as one.
"""
import json
import os
import re
import time
from collections import Counter
from html import escape

INTERVAL = 2
TOP = 4
WIDTH = 16
INTERPRETER = re.compile(r"(python|node|bash|sh|perl|ruby|java)[\d.]*$")


def program(pid, comm):
    """Short name: the program file, or the script if an interpreter runs it."""
    try:
        with open(f"/proc/{pid}/cmdline") as f:
            args = [a for a in f.read().split("\0") if a]
    except (OSError, UnicodeDecodeError):
        args = []
    if not args:
        return comm.split("/")[0]  # kernel threads: kworker/3:1 -> kworker
    try:
        path = os.readlink(f"/proc/{pid}/exe").removesuffix(" (deleted)")
    except OSError:  # somebody else's process
        path = args[0].split(" ")[0].rstrip(":")
    name = os.path.basename(path)
    if found := INTERPRETER.match(name):
        script = next((a for a in args[1:] if not a.startswith("-")), "")
        # not the text of `sh -c "..."`
        name = os.path.basename(script) if script and " " not in script else found[1]
    elif re.match(r"\d+(\.\d+)+$", name):  # .../claude/versions/2.1.351 -> claude
        parts = [p for p in path.split("/")[:-1] if p not in ("", "versions", "bin")]
        name = parts[-1] if parts else comm
    name = re.sub(r"^(com|org|io)\.([^.]+)\..+", r"\2", name)  # com.docker.backend -> docker
    return re.sub(r"(-system-x86_64|-bin|\.(py|js|sh|exe))$", "", name) or comm


def total():
    with open("/proc/stat") as f:
        ticks = [int(n) for n in f.readline().split()[1:9]]
    return sum(ticks), ticks[3] + ticks[4]


def processes():
    """{(pid, start time): (ticks used so far, name)}"""
    used = {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/stat", errors="replace") as f:
                head, tail = f.read().rsplit(")", 1)
        except OSError:  # already gone
            continue
        fields = tail.split()
        used[pid, fields[19]] = int(fields[11]) + int(fields[12]), head.split("(", 1)[1]
    return used


def line(name, share):
    name = name if len(name) <= WIDTH else name[: WIDTH - 1] + "…"
    return escape(f"{name:<{WIDTH}} {share:5.1f}%")


def main():
    names = {}
    (all0, idle0), used0 = total(), processes()
    time.sleep(0.5)
    while True:
        (all1, idle1), used1 = total(), processes()
        span = max(all1 - all0, 1)
        load = round(100 * (1 - (idle1 - idle0) / span))
        load = min(max(load, 0), 100)

        apps = Counter()
        for key, (ticks, comm) in used1.items():
            spent = ticks - used0.get(key, (0,))[0]
            if spent > 0:
                if (key, comm) not in names:  # a process can turn into another program
                    names[key, comm] = program(key[0], comm)
                apps[names[key, comm]] += spent
        names = {k: name for k, name in names.items() if k[0] in used1}

        top = "\n".join(line(n, 100 * s / span) for n, s in apps.most_common(TOP))
        print(json.dumps({
            "text": str(load),
            "percentage": load,
            "class": "critical" if load >= 90 else "warning" if load >= 70 else "",
            "tooltip": f"<tt>{top or 'Idle'}</tt>",
        }), flush=True)
        all0, idle0, used0 = all1, idle1, used1
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except (BrokenPipeError, KeyboardInterrupt):
        os._exit(0)
