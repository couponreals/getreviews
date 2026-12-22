#!/usr/bin/env python3
"""Download the Awin product feeds listed in the AWIN_FEED_URLS secret.

The secret holds one Create-a-Feed URL per line. The URLs contain a private key,
so they are never printed. Files go to feeds/auto/, which is not committed.
A failed download keeps the previous copy; deals.py ignores copies over 3 days old.
"""
import hashlib
import os
import random
import re
import shutil
import time
import urllib.request
from urllib.parse import quote, urlsplit
from pathlib import Path

DEST = Path(__file__).resolve().parent.parent / "feeds" / "auto"
FRESH_HOURS = 6     # don't download again on every push


# The columns deals.py reads. Awin refuses links over about 8,000 characters, which
# "Select All" columns plus a few hundred stores easily exceeds.
COLUMNS = """aw_deep_link product_name merchant_name merchant_id brand_name merchant_image_url large_image
aw_image_url search_price store_price product_price_old rrp_price currency in_stock is_for_sale stock_status
valid_from valid_to category_name merchant_category""".split()


def slim(url):
    """The same link, asking only for the columns we use."""
    def keep(m):
        cols = [c for c in re.split(r",|%2C", m.group(2), flags=re.I) if c in COLUMNS]
        return m.group(1) + (",".join(cols) or m.group(2))
    return re.sub(r"(/columns/)([^/]+)", keep, url)


def shape(url):
    """The URL without its values, e.g. 'productdata.awin.com /datafeed/download/apikey/*/fid/*'."""
    parts = urlsplit(url)
    known = {"datafeed", "download", "list", "apikey", "language", "fid", "bid", "cid", "columns", "format",
             "csv", "delimiter", "compression", "gzip", "zip", "adultcontent", "productdata-darwin-download",
             "publisher", "feedList", "awin", "create-a-feed", "affiliate"}
    path = "/".join(s if s in known or not s else "*" for s in parts.path.split("/"))
    host = parts.hostname or ""
    # Sizes only: "fid 12 items/70 chars" tells a too long link from a broken one.
    seg = parts.path.split("/")
    sizes = ", ".join(f"{k} {v.count(',') + 1} items/{len(v)} chars" for k, v in zip(seg, seg[1:])
                      if k in ("language", "cid", "fid", "bid", "columns", "delimiter", "adultcontent"))
    odd = "".join(sorted(set(re.sub(r"[\w/:,.%-]", "", url))))
    path += f" ({len(url)} chars; {sizes}; unusual characters: {ascii(odd)})"
    return f"{host if host.endswith('awin.com') else '(not an awin.com address)'} {path}{' ?*' if parts.query else ''}"


def answer(error, url):
    """First words of the server's reply, without anything that also appears in the URL."""
    if not hasattr(error, "read"):
        return ""
    text = re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", error.read(4000).decode("utf-8", "replace"), flags=re.S)
    for piece in re.split(r"[/?&=]", url):
        if len(piece) > 5:
            text = text.replace(piece, "*")
    text = re.sub(r"\b(?=\w*\d)\w{12,}\b", "*", text)
    return " ".join(text.split())[:200]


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
                # Awin's links can hold characters such as | that browsers encode but urllib doesn't.
                req = urllib.request.Request(quote(slim(url), safe="/:?&=%,+;~"), headers={"User-Agent": "feed-fetcher/1.0"})
                with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
                    shutil.copyfileobj(r, f)
                if not tmp.stat().st_size:
                    raise ValueError("empty file")
                tmp.replace(path)
                print(f"Feed {i}: downloaded {path.stat().st_size:,} bytes")
                break
            except Exception as e:
                tmp.unlink(missing_ok=True)
                # Never print the URL or the raw error: the log is public and the URL holds a key.
                print(f"::warning::Feed {i}: attempt {attempt + 1} failed ({type(e).__name__} {getattr(e, 'code', '')}) "
                      f"for {shape(slim(url))} | {answer(e, url)}")
                if getattr(e, "code", None) in (400, 401, 403, 404):
                    break       # trying again won't change the answer
                if attempt < 2:
                    time.sleep(random.uniform(20, 40))


if __name__ == "__main__":
    main()
