#!/usr/bin/env python3
"""Download the Awin product feeds listed in the AWIN_FEED_URLS secret.

The secret holds one Create-a-Feed URL per line. The URLs contain a private key,
so they are never printed. Files go to feeds/auto/, which is not committed.
A failed download keeps the previous copy; deals.py ignores copies over 3 days old.
"""
import hashlib
import os
import random
import shutil
import time
import urllib.request
from pathlib import Path

DEST = Path(__file__).resolve().parent.parent / "feeds" / "auto"
FRESH_HOURS = 6     # don't download again on every push


def main():
    urls = [u.strip() for u in os.environ.get("AWIN_FEED_URLS", "").splitlines() if u.strip()]
    DEST.mkdir(parents=True, exist_ok=True)
    wanted = {DEST / (hashlib.sha256(u.encode()).hexdigest()[:12] + ".feed"): u for u in urls}
    for old in DEST.glob("*"):
        if old not in wanted:
            old.unlink()
    for i, (path, url) in enumerate(wanted.items(), 1):
        if path.exists() and time.time() - path.stat().st_mtime < FRESH_HOURS * 3600:
            print(f"Feed {i}: still fresh")
            continue
        tmp = path.with_suffix(".part")
        for attempt in range(3):
            try:
                if not url.startswith("https://"):
                    raise ValueError("not an https URL")
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
                    shutil.copyfileobj(r, f)
                if not tmp.stat().st_size:
                    raise ValueError("empty file")
                tmp.replace(path)
                print(f"Feed {i}: downloaded {path.stat().st_size:,} bytes")
                break
            except Exception as e:
                tmp.unlink(missing_ok=True)
                # Only the kind of error: its message could contain the URL.
                print(f"::warning::Feed {i}: attempt {attempt + 1} failed ({type(e).__name__} {getattr(e, 'code', '')})")
                if attempt < 2:
                    time.sleep(random.uniform(20, 40))


if __name__ == "__main__":
    main()
