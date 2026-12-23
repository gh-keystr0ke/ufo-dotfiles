#!/usr/bin/env python3
"""Show the eww desktop widgets only while the active workspace has no windows."""
import fcntl
import json
import os
import select
import socket
import subprocess
import sys
import time

RUN = os.environ["XDG_RUNTIME_DIR"]
SIG = os.environ["HYPRLAND_INSTANCE_SIGNATURE"]
BASE = f"{RUN}/hypr/{SIG}/"
EWW = ["eww"] + (["-c", os.environ["EWW_DIR"]] if os.environ.get("EWW_DIR") else [])
DESK = ["desk_left", "desk_right", "desk_mail"]
EVENTS = (b"workspace", b"openwindow", b"closewindow", b"movewindow", b"focusedmon",
          b"activespecial", b"monitor", b"configreloaded")


def ask(cmd):
    with socket.socket(socket.AF_UNIX) as s:
        s.connect(BASE + ".socket.sock")
        s.sendall(cmd.encode())
        buf = b""
        while chunk := s.recv(65536):
            buf += chunk
    return json.loads(buf)


def empty():
    # monitor 0 is where the widgets live
    mon = min(ask("j/monitors"), key=lambda m: m["id"])
    if (mon.get("specialWorkspace") or {}).get("id"):
        return False
    ws = mon["activeWorkspace"]["id"]
    return not any(c["workspace"]["id"] == ws and c.get("mapped", True) for c in ask("j/clients"))


def eww(*args):
    return subprocess.run(EWW + list(args), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          text=True, timeout=15)


def apply(show):
    try:
        if show:
            eww("open-many", *DESK)
        else:
            active = eww("active-windows").stdout
            names = [w for w in DESK + ["note_view"] if w + ":" in active]
            if names:
                eww("close", *names)
        return True
    except subprocess.TimeoutExpired:
        return False


def main():
    lock = open(f"{RUN}/eww-desk-{SIG[-12:]}.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("already running")
    os.set_inheritable(lock.fileno(), False)

    ev = socket.socket(socket.AF_UNIX)
    ev.connect(BASE + ".socket2.sock")
    if eww("ping").returncode:
        subprocess.run(EWW + ["daemon"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)

    state = None
    dirty = True
    while True:
        if dirty:
            want = empty()
            if want != state and apply(want):
                state = want
            dirty = False
        data = ev.recv(65536)
        if not data:
            return  # Hyprland is gone
        # let a burst of events settle before looking at the result
        while select.select([ev], [], [], 0.05)[0]:
            more = ev.recv(65536)
            if not more:
                return
            data += more
        dirty = any(l.startswith(EVENTS) for l in data.split(b"\n"))


if __name__ == "__main__":
    main()
