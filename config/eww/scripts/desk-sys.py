#!/usr/bin/env python3
"""eww deflisten: system stats as one JSON line every INTERVAL seconds.

`desk-sys.py record` keeps the CPU/RAM history for the charts. It is started from here and
stays in the background, because eww stops this script while the desktop is covered.
"""
import collections
import fcntl
import glob
import json
import os
import shutil
import subprocess
import sys
import time

INTERVAL = 2
RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/eww-sys"  # tmpfs, so the disk is not touched
HISTORY = RUN + "/history"
STEP, SPAN = 5, 20 * 60  # seconds
W, H = 422, 200  # the free space inside the system card
COLOR = "#b4befe"


def read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def cpu_times():
    v = list(map(int, read("/proc/stat").splitlines()[0].split()[1:9]))
    return sum(v), v[3] + v[4]


def default_iface():
    for line in read("/proc/net/route").splitlines()[1:]:
        p = line.split()
        if p[1] == "00000000":
            return p[0]
    return ""


def net_bytes(dev):
    if not dev:
        return 0, 0
    base = f"/sys/class/net/{dev}/statistics/"
    return int(read(base + "rx_bytes") or 0), int(read(base + "tx_bytes") or 0)


def rate(bps):
    for unit in ("B", "KB", "MB"):
        if bps < 1000:
            return f"{bps:.0f} {unit}/s" if unit != "MB" else f"{bps:.1f} {unit}/s"
        bps /= 1000
    return f"{bps:.1f} GB/s"


def temps():
    """CPU temperature and one entry per NVMe drive, in C."""
    cpu, drives = 0, []
    for d in glob.glob("/sys/class/hwmon/hwmon*"):
        name = read(d + "/name").strip()
        t = int(read(d + "/temp1_input") or 0) // 1000
        if name in ("k10temp", "zenpower", "coretemp"):
            cpu = max(cpu, t)
        elif name == "nvme":
            model = read(d + "/device/model").strip()
            dev = os.path.basename(os.path.realpath(d + "/device"))
            drives.append({"dev": dev, "name": model.replace("Samsung SSD ", "").replace(" EVO Plus", ""),
                           "model": f"{model} ({dev})", "t": t, "c": level(t, 60, 75)})
    return cpu, sorted(drives, key=lambda x: x["dev"])


def gpu():
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,temperature.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3).stdout
        u, t = out.splitlines()[0].split(",")
        return int(float(u)), int(float(t))
    except Exception:
        return 0, 0


def uptime():
    s = int(float(read("/proc/uptime").split()[0]))
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return f"{d}d {h}h" if d else f"{h}h {m}m"


def level(p, warn=70, crit=90):
    return "high" if p >= crit else "medium" if p >= warn else "low"


def ram_kb():
    mem = {l.split(":")[0]: int(l.split()[1]) for l in read("/proc/meminfo").splitlines()}
    return mem["MemTotal"] - mem["MemAvailable"], mem["MemTotal"]


def record():
    """Append a sample every STEP seconds; CPU is the average over the step."""
    os.makedirs(RUN, exist_ok=True)
    lock = open(RUN + "/lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return  # already running
    rows = collections.deque(read(HISTORY).splitlines(), maxlen=SPAN // STEP + 1)
    total, idle = cpu_times()
    while True:
        time.sleep(STEP)
        t2, i2 = cpu_times()
        used, size = ram_kb()
        rows.append(f"{time.time():.0f} {100 * (1 - (i2 - idle) / max(1, t2 - total)):.1f} {100 * used / size:.1f}")
        total, idle = t2, i2
        with open(HISTORY + ".tmp", "w") as f:
            f.write("\n".join(rows) + "\n")
        os.replace(HISTORY + ".tmp", HISTORY)


def svg(pts):
    """Area chart of (time, percent) points; the right edge is the last sample."""
    now, left, bottom = pts[-1][0], 34, H - 22

    def x(t): return W - 5 - (now - t) / SPAN * (W - 5 - left)
    def y(v): return bottom - max(0, min(100, v)) / 100 * (bottom - 8)
    text = '<text x="{:.1f}" y="{:.1f}" text-anchor="{}" fill="#a6adc8" font-family="Inter, Noto Sans" font-size="11">{}</text>'
    body = []
    for v in (0, 25, 50, 75, 100):
        body.append(f'<line x1="{left}" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="#cdd6f4" '
                    f'stroke-opacity="{.08 if v else .18}"/>')
        if v % 50 == 0:
            body.append(text.format(left - 6, y(v) + 4, "end", f"{v}%"))
    for m in range(0, SPAN // 60 + 1, 5):
        body.append(text.format(x(now - m * 60), H - 4, "middle" if m else "end", f"{m} min" if m else "now"))
    segs = []  # split where the machine slept, so gaps are not drawn as data
    for p in pts:
        if not segs or p[0] - segs[-1][-1][0] > STEP * 4:
            segs.append([])
        segs[-1].append(p)
    for seg in segs:
        line = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in seg)
        body.append(f'<polygon points="{x(seg[0][0]):.1f},{y(0)} {line} {x(seg[-1][0]):.1f},{y(0)}" '
                    f'fill="{COLOR}" fill-opacity=".18"/>')
        body.append(f'<polyline points="{line}" fill="none" stroke="{COLOR}" stroke-width="2" '
                    'stroke-linejoin="round" stroke-linecap="round"/>')
    body.append(f'<circle cx="{x(now):.1f}" cy="{y(pts[-1][1]):.1f}" r="4" fill="{COLOR}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{"".join(body)}</svg>'


def charts():
    """Draw the history as {name: file}; eww reloads an image only when its path changes."""
    now = time.time()
    out = {}
    try:
        rows = [tuple(map(float, l.split())) for l in read(HISTORY).splitlines()]
        rows = [r for r in rows if 0 <= now - r[0] <= SPAN]
        if len(rows) < 2:
            return out
        for i, name in ((1, "cpu"), (2, "ram")):
            path = f"{RUN}/{name}-{rows[-1][0]:.0f}.svg"
            if not os.path.exists(path):
                with open(path, "w") as f:
                    f.write(svg([(r[0], r[i]) for r in rows]))
                # keep the previous files: eww may still be showing one
                for old in sorted(glob.glob(f"{RUN}/{name}-*.svg"))[:-3]:
                    os.remove(old)
            out[name] = path
    except (OSError, ValueError, IndexError):
        pass
    return out


def main():
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "record"], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    dev = default_iface()
    total, idle = cpu_times()
    rx, tx = net_bytes(dev)
    last = time.monotonic()
    time.sleep(0.4)  # short first sample so the card fills in at once
    tick = 0
    g_use = g_temp = 0
    while True:
        t2, i2 = cpu_times()
        cpu = round(100 * (1 - (i2 - idle) / max(1, t2 - total)))
        total, idle = t2, i2

        cur = default_iface()
        r2, s2 = net_bytes(cur)
        n = time.monotonic()
        dt = n - last if cur == dev else 0
        down = max(0, r2 - rx) / dt if dt else 0
        up = max(0, s2 - tx) / dt if dt else 0
        dev, rx, tx, last = cur, r2, s2, n

        used, size = ram_kb()
        ram = round(100 * used / size)
        du = shutil.disk_usage(os.path.expanduser("~"))
        disk = round(100 * du.used / (du.used + du.free))
        if tick % 2 == 0:
            g_use, g_temp = gpu()
        tick += 1
        t_cpu, drives = temps()

        print(json.dumps({
            "cpu": cpu, "cpu_c": level(cpu), "ram": ram, "ram_c": level(ram, 75, 90),
            "disk": disk, "disk_c": level(disk, 80, 92), "gpu": g_use, "gpu_c": level(g_use),
            "ram_text": f"{used / 1048576:.1f} / {size / 1048576:.0f} GB",
            "disk_text": f"{du.free / 1e9:.0f} GB free",
            "t_cpu": t_cpu, "t_gpu": g_temp, "drives": drives,
            "t_cpu_c": level(t_cpu, 75, 88), "t_gpu_c": level(g_temp, 75, 85),
            "down": rate(down), "up": rate(up), "iface": dev or "offline",
            "load": read("/proc/loadavg").split()[0], "uptime": uptime(),
            "charts": charts(),
        }, ensure_ascii=False), flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        record() if sys.argv[1:] == ["record"] else main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
