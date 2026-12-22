#!/usr/bin/env bash
# Current weather + 3 day forecast for Paphos as JSON (wttr.in).
city="${WEATHER_CITY:-Paphos}"
raw="$(curl -sf --max-time 8 "https://wttr.in/${city}?format=j1&lang=ru")" || exit 1
echo "$raw" | jq -c --arg city "Пафос" --arg today "$(date +%F)" '
  def icon(c): (c|tonumber) as $c |
    if $c == 113 then "󰖙"
    elif $c == 116 then "󰖕"
    elif ($c == 119 or $c == 122) then "󰖐"
    elif ($c == 143 or $c == 248 or $c == 260) then "󰖑"
    elif ([200,386,389,392,395] | index($c)) then "󰖓"
    elif ([179,182,185,227,230,281,284,311,314,317,320,323,326,329,332,335,338,350,362,365,368,371,374,377] | index($c)) then "󰖘"
    else "󰖗" end;
  def wd(d): (d | strptime("%Y-%m-%d") | mktime | strftime("%u") | tonumber) as $n |
    ["пн","вт","ср","чт","пт","сб","вс"][$n-1];
  def h24(t): t | strptime("%I:%M %p") | mktime | strftime("%H:%M");
  .current_condition[0] as $c | {
    city: $city,
    temp: $c.temp_C, feels: $c.FeelsLikeC, humidity: $c.humidity,
    wind: ((($c.windspeedKmph|tonumber) / 3.6 * 10 | round) / 10 | tostring),
    desc: (($c.lang_ru[0].value // $c.weatherDesc[0].value) | ascii_downcase? // .),
    icon: icon($c.weatherCode),
    sunrise: h24(.weather[0].astronomy[0].sunrise), sunset: h24(.weather[0].astronomy[0].sunset),
    days: [.weather[] | select(.date >= $today) | {day: wd(.date), max: .maxtempC, min: .mintempC,
                         icon: icon(.hourly[4].weatherCode)}]
  }'
