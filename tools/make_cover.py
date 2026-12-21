#!/usr/bin/env python3
"""Make a 1200x630 cover image for a post.

Usage:  python tools/make_cover.py content/posts/my-post.md
        python tools/make_cover.py --all          (every post that has no cover yet)

Reads the post's front matter (title, category, icon) and writes
static/images/<slug>.jpg, which build.py uses for the article header,
the post cards and the social-share preview (og:image).
Needs Pillow (pip install pillow). Fonts: Inter if installed, else DejaVu Sans.
"""
import re
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "images"
W, H = 1200, 630

BRAND = (15, 92, 74)
BRAND_DARK = (10, 67, 54)
ACCENT = (242, 169, 59)
INK = (28, 36, 33)
INK2 = (74, 87, 82)
CATS = {  # soft background, deeper shade for shapes, label
    "earn-money": ((228, 243, 233), (186, 222, 199), "EARN MONEY"),
    "save-money": ((253, 233, 228), (246, 196, 184), "SAVE MONEY"),
    "free-stuff": ((236, 232, 251), (205, 195, 244), "FREE STUFF"),
    "store-guides": ((227, 238, 251), (186, 211, 242), "STORE GUIDES"),
}

FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/usr/share/fonts/truetype/inter",
             "/Library/Fonts", str(Path.home() / ".fonts")]
EMOJI_FONTS = ["/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf",
               "/System/Library/Fonts/Apple Color Emoji.ttc"]


def font(weight, size):
    for d in FONT_DIRS:
        for ext in ("otf", "ttf"):
            f = Path(d) / f"Inter-{weight}.{ext}"
            if f.exists():
                return ImageFont.truetype(str(f), size)
    fallback = "DejaVuSans-Bold.ttf" if weight in ("Bold", "ExtraBold", "SemiBold") else "DejaVuSans.ttf"
    return ImageFont.truetype(fallback, size)


def read_meta(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    meta = yaml.safe_load(m.group(1)) if m else {}
    meta["slug"] = meta.get("slug") or path.stem
    return meta


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_title(draw, title, max_w, max_h):
    for size in range(76, 38, -2):
        fnt = font("ExtraBold", size)
        lines = wrap(draw, title, fnt, max_w)
        line_h = int(size * 1.12)
        if len(lines) * line_h <= max_h and len(lines) <= 4:
            return fnt, lines, line_h
    fnt = font("ExtraBold", 40)
    return fnt, wrap(draw, title, fnt, max_w)[:4], 45


def emoji_tile(char, px):
    for f in EMOJI_FONTS:
        if not Path(f).exists():
            continue
        try:
            efont = ImageFont.truetype(f, 109)  # Noto Color Emoji only renders at 109
            tile = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
            ImageDraw.Draw(tile).text((80, 80), char, font=efont, embedded_color=True, anchor="mm")
            bbox = tile.getbbox()
            if bbox:
                return tile.crop(bbox).resize((px, px), Image.LANCZOS)
        except OSError:
            continue
    return None


def make(meta):
    cat = meta.get("category", "earn-money")
    soft, deep, label = CATS.get(cat, CATS["earn-money"])
    img = Image.new("RGB", (W, H), soft)
    d = ImageDraw.Draw(img)

    # decorative shapes on the right
    d.ellipse((780, -140, 1340, 420), fill=deep)
    d.ellipse((960, 360, 1300, 700), fill=tuple(min(255, c + 18) for c in deep))
    d.rounded_rectangle((0, H - 14, W, H), radius=0, fill=BRAND)
    d.rounded_rectangle((0, H - 14, 260, H), radius=0, fill=ACCENT)

    # icon badge with soft shadow
    cx, cy, r = 985, 300, 150
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse((cx - r + 8, cy - r + 18, cx + r + 8, cy + r + 18), fill=(20, 40, 30, 60))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    img.paste(shadow, (0, 0), shadow)
    d = ImageDraw.Draw(img)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 255, 255))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=BRAND, width=6)
    icon = str(meta.get("icon") or "")
    tile = emoji_tile(icon, 170) if icon else None
    if tile:
        img.paste(tile, (cx - 85, cy - 85), tile)
    else:  # simple check mark if no emoji font
        d.line([(cx - 60, cy + 5), (cx - 15, cy + 50), (cx + 65, cy - 45)], fill=BRAND, width=26, joint="curve")
    # small accent dot like the logo
    d.ellipse((cx + 92, cy - 150, cx + 142, cy - 100), fill=ACCENT)

    # brand + category label
    x = 72
    d.rounded_rectangle((x, 64, x + 44, 108), radius=12, fill=BRAND)
    d.line([(x + 12, 87), (x + 19, 95), (x + 33, 78)], fill=(255, 255, 255), width=5, joint="curve")
    d.text((x + 58, 86), "Gets", font=font("ExtraBold", 30), fill=INK, anchor="lm")
    gw = d.textlength("Gets", font=font("ExtraBold", 30))
    d.text((x + 58 + gw, 86), "Review", font=font("ExtraBold", 30), fill=BRAND, anchor="lm")
    lf = font("Bold", 20)
    lw = d.textlength(label, font=lf)
    d.rounded_rectangle((x, 140, x + lw + 36, 180), radius=20, fill=BRAND)
    d.text((x + 18, 160), label, font=lf, fill=(255, 255, 255), anchor="lm")

    # title
    fnt, lines, lh = fit_title(d, str(meta["title"]), 700 - x, 330)
    y = 214 + (330 - len(lines) * lh) // 2
    for line in lines:
        d.text((x, y), line, font=fnt, fill=INK)
        y += lh

    d.text((x, 578), "getsreview.com", font=font("SemiBold", 22), fill=INK2, anchor="lm")
    OUT.mkdir(parents=True, exist_ok=True)
    dest = OUT / f"{meta['slug']}.jpg"
    img.save(dest, "JPEG", quality=86, optimize=True, progressive=True)
    return dest


def main(args):
    if not args:
        raise SystemExit(__doc__)
    if args == ["--all"]:
        paths = [p for p in sorted((ROOT / "content/posts").glob("*.md"))
                 if not (OUT / f"{p.stem}.jpg").exists()]
    else:
        paths = [Path(a) for a in args]
    for p in paths:
        print("wrote", make(read_meta(p)).relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv[1:])
