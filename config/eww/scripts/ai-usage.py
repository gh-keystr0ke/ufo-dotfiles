#!/usr/bin/env python3
"""Collect AI agent usage limits and print one JSON object.

Sources:
  claude - `claude -p /usage` (real session/week percentages + reset times)
  codex  - rate_limits written by Codex CLI into ~/.codex/sessions/**/*.jsonl
  gemini - no public quota API: count model requests from Antigravity CLI logs

If a source fails, the previous value from the cache is reused (marked stale).
"""
import datetime as dt
import glob
import json
import os
import re
import subprocess

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache/eww/ai-usage.json")
TRACK_PX = 144


def now():
    return dt.datetime.now().astimezone()


def px(pct):
    if pct is None or pct <= 0:
        return 0
    return max(6, min(TRACK_PX, int(round(pct * TRACK_PX / 100))))


def human_left(target):
    if target is None:
        return ""
    secs = int((target - now()).total_seconds())
    if secs <= 0:
        return "сброшено"
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    if d:
        return f"через {d}д {h}ч"
    if h:
        return f"через {h}ч {m}м"
    return f"через {max(m, 1)}м"


def provider(name, five, seven, r5=None, r7=None, kind="pct", **extra):
    out = {
        "name": name,
        "ok": True,
        "stale": False,
        "kind": kind,
        "five": int(round(five or 0)),
        "seven": int(round(seven or 0)),
        "five_px": px(five) if kind == "pct" else 0,
        "seven_px": px(seven) if kind == "pct" else 0,
        "reset5": human_left(r5),
        "reset7": human_left(r7),
        "reset5_at": int(r5.timestamp()) if r5 else 0,
        "reset7_at": int(r7.timestamp()) if r7 else 0,
    }
    out.update(extra)
    return out


# ---------------------------------------------------------------- claude
def parse_claude_reset(text):
    text = re.sub(r"\s*\(.*?\)", "", text).strip()
    n = now()
    for fmt in ("%b %d, %I:%M%p", "%b %d, %I%p", "%I:%M%p", "%I%p"):
        try:
            # an explicit year keeps strptime unambiguous for "Feb 29"
            t = dt.datetime.strptime(f"{n.year} {text}", "%Y " + fmt)
        except ValueError:
            continue
        if "%b" in fmt:
            t = t.replace(year=n.year)
        else:
            t = t.replace(year=n.year, month=n.month, day=n.day)
        t = t.replace(tzinfo=n.tzinfo)
        if t < n - dt.timedelta(days=1):
            t = t.replace(year=t.year + 1)
        return t
    return None


def get_claude():
    res = subprocess.run(
        [os.path.join(HOME, ".local/bin/claude"), "-p", "/usage"],
        capture_output=True, text=True, timeout=40,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[:200])
    out = res.stdout
    s = re.search(r"Current session:\s*(\d+)%[^\n]*?resets\s+([^\n]+)", out)
    w = re.search(r"Current week \(all models\):\s*(\d+)%[^\n]*?resets\s+([^\n]+)", out) or \
        re.search(r"Current week[^\n]*?:\s*(\d+)%[^\n]*?resets\s+([^\n]+)", out)
    if not s and not w:
        raise RuntimeError("cannot parse /usage output")
    five = int(s.group(1)) if s else 0
    seven = int(w.group(1)) if w else 0
    r5 = parse_claude_reset(s.group(2)) if s else None
    r7 = parse_claude_reset(w.group(2)) if w else None
    if r5 and r5 <= now():
        five = 0
    return provider("Claude", five, seven, r5, r7)


# ---------------------------------------------------------------- codex
def get_codex():
    files = glob.glob(os.path.join(HOME, ".codex/sessions/**/*.jsonl"), recursive=True)
    files.sort(key=os.path.getmtime, reverse=True)
    for path in files[:40]:
        try:
            with open(path, errors="ignore") as f:
                lines = f.readlines()
        except OSError:
            continue
        for line in reversed(lines):
            if '"rate_limits"' not in line or '"used_percent"' not in line:
                continue
            try:
                obj = json.loads(line)
            except ValueError:
                continue
            rl = find_key(obj, "rate_limits")
            if not rl or not rl.get("primary"):
                continue
            p, s = rl.get("primary") or {}, rl.get("secondary") or {}
            r5 = ts(p.get("resets_at"))
            r7 = ts(s.get("resets_at"))
            five = p.get("used_percent", 0) if not (r5 and r5 <= now()) else 0
            seven = s.get("used_percent", 0) if not (r7 and r7 <= now()) else 0
            return provider("Codex", five, seven, r5, r7, plan=rl.get("plan_type") or "")
    raise RuntimeError("no rate_limits in codex sessions")


def ts(v):
    if not v:
        return None
    return dt.datetime.fromtimestamp(int(v)).astimezone()


def find_key(obj, key):
    if isinstance(obj, dict):
        if key in obj:
            return obj[key]
        for v in obj.values():
            r = find_key(v, key)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, key)
            if r is not None:
                return r
    return None


# ---------------------------------------------------------------- gemini
def get_gemini():
    n = now().replace(tzinfo=None)
    five = seven = 0
    pat = re.compile(r"^[IWE](\d{2})(\d{2})\s+(\d{2}):(\d{2}):(\d{2})")
    for path in glob.glob(os.path.join(HOME, ".gemini/antigravity-cli/log/cli-*.log")):
        if (n - dt.datetime.fromtimestamp(os.path.getmtime(path))).days > 8:
            continue
        m = re.search(r"cli-(\d{4})", os.path.basename(path))
        year = int(m.group(1)) if m else n.year
        with open(path, errors="ignore") as f:
            for line in f:
                if "GenerateContent" not in line and "generateContent" not in line:
                    continue
                g = pat.match(line)
                if not g:
                    continue
                mo, d, hh, mm, ss = map(int, g.groups())
                try:
                    t = dt.datetime(year, mo, d, hh, mm, ss)
                except ValueError:
                    continue
                hours = (n - t).total_seconds() / 3600
                if 0 <= hours <= 5:
                    five += 1
                if 0 <= hours <= 168:
                    seven += 1
    return provider("Gemini", five, seven, kind="count")


# ---------------------------------------------------------------- main
def load_cache():
    try:
        with open(CACHE) as f:
            return json.load(f)
    except Exception:
        return {}


def main():
    prev = load_cache()
    result = {}
    for key, fn in (("claude", get_claude), ("codex", get_codex), ("gemini", get_gemini)):
        try:
            result[key] = fn()
        except Exception as e:  # keep the last good value
            old = prev.get(key)
            if isinstance(old, dict) and old.get("name"):
                old = dict(old)
                old["stale"] = True
                for w in ("5", "7"):
                    at = old.get(f"reset{w}_at") or 0
                    old[f"reset{w}"] = human_left(ts(at)) if at else old.get(f"reset{w}", "")
                result[key] = old
            else:
                result[key] = provider(key.capitalize(), 0, 0, kind="pct")
                result[key]["ok"] = False
            result[key]["error"] = str(e)[:160]
    pct = [result[k][w] for k in ("claude", "codex") if result[k]["ok"] for w in ("five", "seven")]
    result["max"] = max(pct) if pct else 0
    result["updated"] = now().strftime("%H:%M")
    result["ts"] = int(now().timestamp())
    for k in ("claude", "codex"):
        old = (prev.get(k) or {}).get("chart")
        if old:
            result[k]["chart"] = old  # replaced by ai-usage-chart.py after this run
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
