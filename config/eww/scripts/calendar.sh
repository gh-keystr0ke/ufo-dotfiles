#!/usr/bin/env bash
set -euo pipefail

python3 - <<'PY'
import calendar
import math
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

LAT = 34.7720
LON = 32.4297
TZ = ZoneInfo("Europe/Nicosia")

today = date.today()
now = datetime.now(TZ)

months = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]

def sunrise_sunset_dt(day: date, lat: float, lon: float, zenith: float = 90.833):
    def calc(is_sunrise: bool):
        n = day.timetuple().tm_yday
        lng_hour = lon / 15.0
        t = n + ((6 - lng_hour) / 24 if is_sunrise else (18 - lng_hour) / 24)

        m = (0.9856 * t) - 3.289
        l = m + (1.916 * math.sin(math.radians(m))) + (0.020 * math.sin(math.radians(2 * m))) + 282.634
        l = l % 360

        ra = math.degrees(math.atan(0.91764 * math.tan(math.radians(l)))) % 360
        l_quadrant = math.floor(l / 90) * 90
        ra_quadrant = math.floor(ra / 90) * 90
        ra = (ra + l_quadrant - ra_quadrant) / 15

        sin_dec = 0.39782 * math.sin(math.radians(l))
        cos_dec = math.cos(math.asin(sin_dec))

        cos_h = (math.cos(math.radians(zenith)) - (sin_dec * math.sin(math.radians(lat)))) / (cos_dec * math.cos(math.radians(lat)))
        if cos_h > 1 or cos_h < -1:
            return None

        h = 360 - math.degrees(math.acos(cos_h)) if is_sunrise else math.degrees(math.acos(cos_h))
        h = h / 15

        local_mean_time = h + ra - (0.06571 * t) - 6.622
        utc_hour = (local_mean_time - lng_hour) % 24

        utc_dt = datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(hours=utc_hour)
        return utc_dt.astimezone(TZ)

    return calc(True), calc(False)

sunrise_dt, sunset_dt = sunrise_sunset_dt(today, LAT, LON)

if sunrise_dt and sunset_dt:
    sunrise = sunrise_dt.strftime("%H:%M")
    sunset = sunset_dt.strftime("%H:%M")

    if now <= sunrise_dt:
        daylight_pct = 0
    elif now >= sunset_dt:
        daylight_pct = 100
    else:
        total = (sunset_dt - sunrise_dt).total_seconds()
        passed = (now - sunrise_dt).total_seconds()
        daylight_pct = round((passed / total) * 100)
else:
    sunrise = "--:--"
    sunset = "--:--"
    daylight_pct = 0

cal = calendar.Calendar(firstweekday=0)

title = f"{months[today.month]} {today.year}"
print(title.center(28))
print(" Mo  Tu  We  Th  Fr  Sa  Su")

for week in cal.monthdayscalendar(today.year, today.month):
    cells = []
    for d in week:
        if d == 0:
            cells.append("    ")
        elif d == today.day:
            cells.append(f"[{d:2d}]")
        else:
            cells.append(f" {d:2d} ")
    print("".join(cells))

print("")
print(f" Daylight {daylight_pct:3d}%  {sunrise} → {sunset}")
PY
