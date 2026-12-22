#!/usr/bin/env python3
"""Draw 24h sparklines (SVG) of the 5h limit and store their paths in the cache JSON.

eww reloads an image only when its path changes, so file names carry a timestamp.
"""
import glob
import json
import os
import time

D = os.path.expanduser("~/.cache/eww")
CACHE, HISTORY, OUT = D + "/ai-usage.json", D + "/ai-usage-history.jsonl", D + "/charts"
W, H, SPAN = 408, 40, 24 * 3600
COLORS = {"claude": "#fab387", "codex": "#94e2d5"}


def rows():
    out = []
    with open(HISTORY) as f:
        for line in f:
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("ts"):  # older rows have no timestamp and held estimated numbers
                out.append(r)
    return out


def segments(pts):
    """Split where the machine was off, so gaps are not drawn as data."""
    seg = []
    for p in pts:
        if seg and p[0] - seg[-1][0] > 1200:
            yield seg
            seg = []
        seg.append(p)
    if seg:
        yield seg


def svg(pts, color, now):
    x = lambda t: W - 3 - (now - t) / SPAN * (W - 6)
    y = lambda v: H - 3 - min(100, v) / 100 * (H - 6)
    body = [f'<line x1="0" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="#cdd6f4" stroke-opacity="{o}"/>'
            for v, o in ((0, .18), (50, .08), (100, .08))]
    for seg in segments(pts):
        line = " ".join(f"{x(t):.1f},{y(v):.1f}" for t, v in seg)
        body.append(f'<polygon points="{x(seg[0][0]):.1f},{y(0)} {line} {x(seg[-1][0]):.1f},{y(0)}" '
                    f'fill="{color}" fill-opacity=".18"/>')
        body.append(f'<polyline points="{line}" fill="none" stroke="{color}" stroke-width="2" '
                    'stroke-linejoin="round" stroke-linecap="round"/>')
    if pts:
        body.append(f'<circle cx="{x(pts[-1][0]):.1f}" cy="{y(pts[-1][1]):.1f}" r="3" fill="{color}"/>')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">{"".join(body)}</svg>'


def main():
    os.makedirs(OUT, exist_ok=True)
    now = int(time.time())
    data = json.load(open(CACHE))
    hist = [r for r in rows() if now - r["ts"] <= SPAN]
    for k, color in COLORS.items():
        pts = [(r["ts"], r[k]["five"]) for r in hist if (r.get(k) or {}).get("ok")]
        path = f"{OUT}/{k}-{now}.svg"
        with open(path, "w") as f:
            f.write(svg(pts, color, now))
        data[k]["chart"] = path
        # keep the previous file: eww may still be showing it
        for old in sorted(glob.glob(f"{OUT}/{k}-*.svg"))[:-3]:
            os.remove(old)
    with open(CACHE + ".tmp", "w") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(CACHE + ".tmp", CACHE)


if __name__ == "__main__":
    main()
