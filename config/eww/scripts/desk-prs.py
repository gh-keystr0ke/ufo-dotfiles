#!/usr/bin/env python3
"""Open PRs/MRs (mine + waiting for my review) from gh and glab as JSON."""
import json
import re
import subprocess
import sys

SAFE_URL = re.compile(r"^https://[A-Za-z0-9._~/%-]+$")  # URLs end up in a shell command


def run(*cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[:120])
    return json.loads(p.stdout or "[]")


items, seen, errors = [], set(), []


def add(host, role, title, url, repo, num, draft):
    if url in seen or not SAFE_URL.match(url):
        return
    seen.add(url)
    items.append({"host": host, "icon": "󰊤" if host == "github" else "󰮠", "role": role,
                  "title": title, "url": url, "ref": f"{repo} #{num}" + (" · черновик" if draft else "")})


for role, flag in (("review", "--review-requested=@me"), ("mine", "--author=@me")):
    try:
        for p in run("gh", "search", "prs", flag, "--state=open", "--limit=20",
                     "--json", "title,url,repository,number,isDraft"):
            add("github", role, p["title"], p["url"], p["repository"]["nameWithOwner"], p["number"], p["isDraft"])
    except Exception:
        errors.append("GitHub")
        break

try:
    me = run("glab", "api", "user")["username"]
    for role, q in (("review", f"scope=all&reviewer_username={me}"), ("mine", "scope=created_by_me")):
        for m in run("glab", "api", f"merge_requests?{q}&state=opened&per_page=20"):
            add("gitlab", role, m["title"], m["web_url"],
                m["references"]["full"].split("!")[0].split("/", 1)[-1], m["iid"], m.get("draft", False))
except Exception:
    errors.append("GitLab")

if len(errors) == 2:
    sys.exit(1)  # keep the cached list while offline
print(json.dumps({"items": items, "count": len(items),
                  "error": ("нет ответа: " + ", ".join(errors)) if errors else ""}, ensure_ascii=False))
