#!/usr/bin/env python3
"""eww deflisten: system stats as one JSON line every INTERVAL seconds."""
import glob
import json
import os
import shutil
import subprocess
import time

INTERVAL = 2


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
    for unit in ("Б", "КБ", "МБ"):
        if bps < 1000:
            return f"{bps:.0f} {unit}/с" if unit != "МБ" else f"{bps:.1f} {unit}/с"
        bps /= 1000
    return f"{bps:.1f} ГБ/с"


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
    return f"{d}д {h}ч" if d else f"{h}ч {m}м"


def level(p, warn=70, crit=90):
    return "high" if p >= crit else "medium" if p >= warn else "low"


def main():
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

        mem = {l.split(":")[0]: int(l.split()[1]) for l in read("/proc/meminfo").splitlines()}
        used = mem["MemTotal"] - mem["MemAvailable"]
        ram = round(100 * used / mem["MemTotal"])
        du = shutil.disk_usage(os.path.expanduser("~"))
        disk = round(100 * du.used / (du.used + du.free))
        if tick % 2 == 0:
            g_use, g_temp = gpu()
        tick += 1
        t_cpu, drives = temps()

        print(json.dumps({
            "cpu": cpu, "cpu_c": level(cpu), "ram": ram, "ram_c": level(ram, 75, 90),
            "disk": disk, "disk_c": level(disk, 80, 92), "gpu": g_use, "gpu_c": level(g_use),
            "ram_text": f"{used / 1048576:.1f} / {mem['MemTotal'] / 1048576:.0f} ГБ",
            "disk_text": f"свободно {du.free / 1e9:.0f} ГБ",
            "t_cpu": t_cpu, "t_gpu": g_temp, "drives": drives,
            "t_cpu_c": level(t_cpu, 75, 88), "t_gpu_c": level(g_temp, 75, 85),
            "down": rate(down), "up": rate(up), "iface": dev or "нет сети",
            "load": read("/proc/loadavg").split()[0], "uptime": uptime(),
        }, ensure_ascii=False), flush=True)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
