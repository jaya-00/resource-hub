#!/usr/bin/env python3
"""Fetch this week's Sage Dining lunch menu and write lunch.json for the site.

Run by the GitHub Action in .github/workflows/update-lunch.yml.
Test by hand:   python3 scripts/update_lunch.py
Test from a saved copy of the data:   python3 scripts/update_lunch.py --file weekly.json
"""
import argparse
import datetime as dt
import json
import sys
import urllib.parse
import urllib.request

# The menu to read. 139388 is "Sacred Heart Upper Fall Menu".
MENU_ID = "139388"
BASE = "https://www.sagedining.com/microsites/getWeeklyMenuItems"

# Order the sections appear in, matching the Sage page.
CATEGORIES = ["Today's Menu Features", "Specials", "Soups", "Salads", "Deli",
              "Entrées", "Sides and Vegetables", "Desserts"]
SHORT = ["Mon", "Tue", "Wed", "Thu", "Fri"]


def fetch(day: dt.date):
    qs = urllib.parse.urlencode({"menuId": MENU_ID, "date": day.strftime("%m/%d/%Y")}, safe="/")
    req = urllib.request.Request(
        BASE + "?" + qs,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; school-lunch-sync/1.0)",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.sagedining.com/",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def build(data, today: dt.date):
    # The data is keyed by date (Sunday to Saturday). Find the Monday of that week.
    dates = sorted(k for k in data if k != "daily")
    parsed = [dt.datetime.strptime(k, "%m/%d/%Y").date() for k in dates]
    monday = next(d for d in parsed if d.weekday() == 0)
    days = []
    for i in range(5):
        d = monday + dt.timedelta(days=i)
        key = d.strftime("%m/%d/%Y")
        day = data.get(key, {})
        stations = []
        for cat in CATEGORIES:
            items = []
            for it in day.get(cat, []):
                if not isinstance(it, dict) or it.get("meal") != "Lunch":
                    continue
                items.append([it["name"].strip(), (it.get("displayStation") or "").strip()])
            if items:
                stations.append([cat, items])
        entry = {"tab": SHORT[i], "name": d.strftime("%A, %B ") + str(d.day)}
        if stations:
            entry["stations"] = stations
        else:
            entry["closed"] = "No lunch is listed for this day."
        days.append(entry)
    return days


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="read a saved copy of the data instead of fetching")
    ap.add_argument("--out", default="lunch.json")
    args = ap.parse_args()
    today = dt.date.today()
    try:
        if args.file:
            data = json.load(open(args.file, encoding="utf-8"))
        else:
            data = fetch(today)
        days = build(data, today)
    except Exception as e:  # leave the last good lunch.json in place
        print("Could not update lunch:", repr(e), file=sys.stderr)
        return 1
    # Safety: never overwrite with an empty week.
    if not any("stations" in d for d in days):
        print("No lunch items found for the week; keeping the existing file.", file=sys.stderr)
        return 1
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(days, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("Wrote", args.out, "with", sum(1 for d in days if "stations" in d), "lunch days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
