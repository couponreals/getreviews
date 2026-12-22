#!/usr/bin/env python3
"""Download a real stock photo from Pexels as a post's cover image.

Usage:  python tools/fetch_photo.py content/posts/my-post.md 4971951
        (the number is the id at the end of the Pexels photo page URL,
         e.g. https://www.pexels.com/photo/woman-grocery-shopping-in-supermarket-4971951/)

Saves static/images/<slug>.jpg (1200x630, cropped) and adds image_credit and
image_source to the post's front matter so the article shows "Photo via Pexels".
Pexels photos are free for commercial use; credit is appreciated, not required.
"""
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(post, photo_id):
    if not photo_id.isdigit():
        raise SystemExit("photo id must be the number from the Pexels URL")
    post = Path(post)
    text = post.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise SystemExit("post has no front matter")
    slug_m = re.search(r"^slug:\s*(\S+)", m.group(1), re.M)
    slug = slug_m.group(1).strip("\"'") if slug_m else post.stem
    url = (f"https://images.pexels.com/photos/{photo_id}/pexels-photo-{photo_id}.jpeg"
           "?auto=compress&cs=tinysrgb&fit=crop&w=1200&h=630")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    if not data.startswith(b"\xff\xd8"):
        raise SystemExit("download is not a JPEG")
    dest = ROOT / "static" / "images" / f"{slug}.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    fm = re.sub(r"^image_(credit|source):.*\n?", "", m.group(1), flags=re.M).rstrip("\n")
    fm += f'\nimage_credit: "Pexels"\nimage_source: "https://www.pexels.com/photo/{photo_id}/"'
    post.write_text(f"---\n{fm}\n---\n" + text[m.end():], encoding="utf-8")
    print(f"wrote {dest.relative_to(ROOT)} ({len(data) // 1024} KB)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
