#!/usr/bin/env bash

provider="$1"   # claude | codex
window="$2"     # five | seven

history="$HOME/.cache/eww/ai-usage-history.jsonl"
out="$HOME/.cache/eww/ai-usage-chart-${provider}-${window}.png"

[ -s "$history" ] || {
  python3 - "$out" <<'PY'
from PIL import Image
import sys
img = Image.new("RGBA", (180, 42), (0, 0, 0, 0))
img.save(sys.argv[1], "PNG")
print(sys.argv[1])
PY
  exit 0
}

python3 - "$history" "$out" "$provider" "$window" <<'PY'
import json
import sys
from PIL import Image, ImageDraw

src, out, provider, window = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]

rows = []
with open(src) as f:
    for line in f:
        try:
            rows.append(json.loads(line))
        except Exception:
            pass

rows = rows[-72:]

w, h = 180, 42
pad = 3
plot_w = w - pad * 2
plot_h = h - pad * 2

vals = []
for r in rows:
    vals.append(float(r.get(provider, {}).get(window, 0) or 0))

if len(vals) == 0:
    vals = [0, 0]
elif len(vals) == 1:
    vals = vals * 2

last = vals[-1]
if last == 0:
    color = (166, 227, 161, 255)   # green
elif last < 50:
    color = (137, 180, 250, 255)   # blue
elif last < 85:
    color = (249, 226, 175, 255)   # yellow
else:
    color = (243, 139, 168, 255)   # red

pts = []
for i, v in enumerate(vals):
    v = max(0, min(100, v))
    x = pad + i * plot_w / max(1, len(vals) - 1)
    y = pad + plot_h - (v / 100.0) * plot_h
    pts.append((x, y))

img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
draw = ImageDraw.Draw(img)

if len(pts) >= 2:
    draw.line(pts, fill=color, width=2)

img.save(out, "PNG")
print(out)
PY
