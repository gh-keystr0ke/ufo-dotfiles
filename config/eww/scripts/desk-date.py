#!/usr/bin/env python3
"""Date helpers for eww: `clock` -> time/date JSON, `cal [offset]` -> month grid JSON."""
import calendar
import datetime as dt
import json
import sys

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

today = dt.date.today()
if sys.argv[1:2] == ["cal"]:
    off = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    m0 = today.year * 12 + today.month - 1 + off
    y, m = m0 // 12, m0 % 12 + 1
    weeks = []
    for w in calendar.Calendar(0).monthdatescalendar(y, m):
        weeks.append([{
            "d": str(d.day),
            "c": "cal-day" + (" other" if d.month != m else "") + (" weekend" if d.weekday() > 4 else "")
                 + (" today" if d == today else ""),
        } for d in w])
    print(json.dumps({"title": f"{MONTHS[m - 1]} {y}", "offset": off, "weeks": weeks}, ensure_ascii=False))
else:
    n = dt.datetime.now()
    print(json.dumps({"time": n.strftime("%H:%M"),
                      "date": f"{DAYS[n.weekday()]}, {n.day} {MONTHS[n.month - 1]}"}, ensure_ascii=False))
