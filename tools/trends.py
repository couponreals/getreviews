#!/usr/bin/env python3
"""Pull keyword ideas from Google Trends (US) for GetsReview's topics.

Usage:  python tools/trends.py               (seed terms below, last 7 days + last 3 months)
        python tools/trends.py "gift cards"  (your own seed terms)

For each seed term prints Google's "Top" and "Rising" related searches.
Rising queries are where new demand is; many are noise (games, news, quiz
questions), so a person or Claude picks the ones that fit the site.
Uses Google Trends' unofficial web endpoints: it can be rate-limited (HTTP 429).
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

SEEDS = ["save money", "make money", "side hustle", "budget", "free stuff",
         "coupons", "cashback", "cheap", "bills"]
WINDOWS = {"now 7-d": "last 7 days", "today 3-m": "last 3 months"}
BASE = "https://trends.google.com/trends"

jar = CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
opener.addheaders = [("User-Agent", "Mozilla/5.0"), ("Accept-Language", "en-US")]


def get_json(url):
    for attempt in range(3):
        try:
            with opener.open(url, timeout=30) as r:
                text = r.read().decode("utf-8")
            return json.loads(text[text.index("{"):])
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            raise


def related(term, window):
    req = {"comparisonItem": [{"keyword": term, "geo": "US", "time": window}], "category": 0, "property": ""}
    ex = get_json(f"{BASE}/api/explore?" + urllib.parse.urlencode({"hl": "en-US", "tz": "0", "req": json.dumps(req)}))
    w = next(x for x in ex["widgets"] if x["id"] == "RELATED_QUERIES")
    data = get_json(f"{BASE}/api/widgetdata/relatedsearches?" + urllib.parse.urlencode(
        {"hl": "en-US", "tz": "0", "req": json.dumps(w["request"]), "token": w["token"]}))
    lists = data["default"]["rankedList"]
    top = [(k["query"], k["formattedValue"]) for k in lists[0]["rankedKeyword"]] if lists else []
    rising = [(k["query"], k["formattedValue"]) for k in lists[1]["rankedKeyword"]] if len(lists) > 1 else []
    return top, rising


def main(seeds):
    opener.open(f"{BASE}/?geo=US", timeout=30).read()  # sets the cookie Trends expects
    for term in seeds:
        for window, label in WINDOWS.items():
            try:
                top, rising = related(term, window)
            except Exception as e:  # keep going with the other seeds
                print(f"\n## {term} ({label}): failed: {e}")
                continue
            print(f"\n## {term} ({label})")
            print("Rising:", "; ".join(f"{q} [{v}]" for q, v in rising[:15] if len(q) < 90) or "-")
            print("Top:", "; ".join(f"{q} [{v}]" for q, v in top[:15]) or "-")
            time.sleep(2)


if __name__ == "__main__":
    main(sys.argv[1:] or SEEDS)
