"""Reads Awin product feeds and picks the products that are really discounted.

Feeds come from two places:
  feeds/*.csv (also .gz, .zip, .jsonl)   uploaded by hand
  feeds/auto/                            downloaded by tools/fetch_feeds.py

Both Awin's own column names and the Google Shopping format are understood.
"""
import csv
import gzip
import html
import io
import json
import re
import time
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

csv.field_size_limit(10_000_000)
AUTO_MAX_AGE_DAYS = 3   # never show prices from an automatic download older than this
SYMBOLS = {"USD": "$", "GBP": "£", "EUR": "€", "CAD": "CA$", "AUD": "A$"}


def parse_price(text):
    """'1,299.00', '15.00 GBP' or '12,50' -> float; None if there is no price."""
    m = re.search(r"\d[\d.,]*", text or "")
    if not m:
        return None
    n = m.group(0).rstrip(".,")
    if "," in n and "." in n:
        n = n.replace(",", "") if n.rfind(".") > n.rfind(",") else n.replace(".", "").replace(",", ".")
    elif "," in n:
        n = n.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}", n) else n.replace(",", "")
    try:
        return float(n)
    except ValueError:
        return None


def parse_date(text):
    m = re.search(r"(\d{4})-(\d\d)-(\d\d)", text or "")
    try:
        return date(*map(int, m.groups())) if m else None
    except ValueError:
        return None


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(text or "")))
    return re.sub(r"\s+", " ", text).strip()


def web_url(text):
    url = (text or "").strip()
    if url.startswith("//"):
        url = "https:" + url
    try:
        parts = urlsplit(url)
    except ValueError:
        return ""
    return url if parts.scheme in ("http", "https") and parts.hostname else ""


def money(amount, currency):
    text = f"{amount:,.2f}"
    return SYMBOLS[currency] + text if currency in SYMBOLS else f"{text} {currency}".strip()


def rows(path):
    """Yield one dict per product, whatever the compression or delimiter."""
    with open(path, "rb") as f:
        magic = f.read(4)
    archive = None
    if magic[:2] == b"\x1f\x8b":
        raw = gzip.open(path, "rb")
    elif magic == b"PK\x03\x04":
        archive = zipfile.ZipFile(path)
        names = [n for n in archive.namelist() if n.lower().endswith((".csv", ".txt", ".tsv", ".jsonl"))]
        if not names:
            raise ValueError("no CSV inside the zip file")
        raw = archive.open(names[0])
    else:
        raw = open(path, "rb")
    try:
        text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
        first = text.readline()
        if first.lstrip().startswith("{"):
            while first:
                if first.strip():
                    yield {k.lower(): v if isinstance(v, str) else "" if v is None else str(v)
                           for k, v in json.loads(first).items()}
                first = text.readline()
            return
        delimiter = max(",;|\t", key=first.count)
        header = [h.strip().lower().removeprefix("g:").replace(" ", "_")
                  for h in next(csv.reader([first], delimiter=delimiter), [])]
        if not {"product_name", "title"} & set(header):
            raise ValueError("no product_name or title column; is this an Awin product feed?")
        for r in csv.reader(text, delimiter=delimiter):
            yield dict(zip(header, r))
    finally:
        raw.close()
        if archive:
            archive.close()


def read_deal(r, cfg, today):
    """Return (deal, None), or (None, reason) when the product is left out."""
    def get(*names):
        return next((r[n].strip() for n in names if (r.get(n) or "").strip()), "")

    name = clean(get("product_name", "title"))
    store = clean(get("merchant_name", "advertiser_name", "brand_name", "brand"))
    sale = parse_price(get("sale_price"))
    list_price = parse_price(get("price"))
    if sale and list_price:                                    # Google Shopping format
        price, old = sale, list_price
        start, _, end = get("sale_price_effective_date").partition("/")
    else:                                                      # Awin format
        price = parse_price(get("search_price", "price", "store_price"))
        old = parse_price(get("product_price_old")) or parse_price(get("rrp_price"))
        start, end = get("valid_from"), get("valid_to")
    if not name or not price:
        return None, "missing name or price"

    text = f"{name} {store} {get('category_name', 'merchant_category', 'product_type', 'google_product_category')}".lower()
    if store.lower() in {s.lower() for s in cfg.get("exclude_stores") or []} or \
            any(re.search(rf"\b{re.escape(w.lower())}s?\b", text) for w in cfg.get("exclude_words") or []):
        return None, "excluded store or word"
    if get("in_stock", "is_for_sale").lower() in ("0", "no", "false") or \
            re.sub(r"[ _-]", "", get("availability", "stock_status").lower()) in ("outofstock", "soldout"):
        return None, "out of stock"
    start, end = parse_date(start), parse_date(end)
    if (start and start > today) or (end and end < today):
        return None, "offer not running today"
    currency = get("currency").upper()
    if not currency:
        m = re.search(r"\b[A-Z]{3}\b", get("sale_price", "search_price", "price"))
        currency = m.group(0) if m else ""
    wanted = cfg.get("currencies") or []
    if wanted and currency not in wanted:
        return None, f"currency {currency or 'unknown'}"
    if not old or old <= price:
        return None, "no discount"
    off = int((old - price) / old * 100 + 1e-6)
    if not cfg.get("min_discount", 10) <= off <= cfg.get("max_discount", 90):
        return None, "discount too small or not believable"

    link = web_url(get("aw_deep_link"))
    if not link:
        # Google-format feeds may hold only the shop's own URL: build the Awin link.
        target, mid = web_url(get("link", "merchant_deep_link")), get("advertiser_id", "merchant_id")
        if target and mid.isdigit() and cfg.get("awin_publisher_id"):
            link = f"https://www.awin1.com/cread.php?awinmid={mid}&awinaffid={cfg['awin_publisher_id']}&ued={quote(target, safe='')}"
    if not link:
        return None, "no Awin tracking link"
    image = web_url(get("merchant_image_url", "large_image", "image_link", "aw_image_url"))
    if not image:
        return None, "no image"
    return {"name": name, "store": store or "Online store", "price": price, "old": old, "off": off,
            "currency": currency, "link": link, "image": re.sub(r"^http:", "https:", image),
            "ends": end}, None


def load_deals(folder, cfg, today=None):
    today = today or date.today()
    folder = Path(folder)
    per_store = cfg.get("max_per_store", 60)
    files = [p for p in sorted(folder.glob("*")) + sorted((folder / "auto").glob("*"))
             if p.is_file() and p.suffix.lower() in (".csv", ".gz", ".zip", ".txt", ".tsv", ".jsonl", ".feed")]
    best = {}       # (store, product) -> deal
    for path in files:
        if path.parent.name == "auto" and time.time() - path.stat().st_mtime > AUTO_MAX_AGE_DAYS * 86400:
            print(f"::warning::{path.name}: download is too old, skipped")
            continue
        skipped, kept = Counter(), 0
        try:
            for r in rows(path):
                d, why = read_deal(r, cfg, today)
                if not d:
                    skipped[why] += 1
                    continue
                kept += 1
                # Sizes and colours of one product share a name: keep the biggest discount.
                key = (d["store"], d["name"].lower())
                if key not in best or d["off"] > best[key]["off"]:
                    best[key] = d
        except Exception as e:      # one bad feed must not take the whole site down
            print(f"::warning::{path.name}: could not read the whole feed ({e})")
        detail = ", ".join(f"{n} {why}" for why, n in skipped.most_common())
        print(f"Feed {path.name}: {kept} deals" + (f"; left out: {detail}" if detail else ""))
    ranked, count, images = [], Counter(), set()
    for d in sorted(best.values(), key=lambda d: (-d["off"], d["name"])):
        if count[d["store"]] >= per_store or d["image"] in images:
            continue
        count[d["store"]] += 1
        images.add(d["image"])
        ranked.append((count[d["store"]], d))
    # Every store's best deal first, then every store's second best, and so on,
    # so that one store with huge discounts doesn't fill the page.
    ranked.sort(key=lambda x: (x[0], -x[1]["off"]))
    out = sorted((d for _, d in ranked[:cfg.get("max_total", 240)]), key=lambda d: -d["off"])
    if out:
        print("On the page, by store:", ", ".join(f"{s} {n}" for s, n in Counter(d["store"] for d in out).most_common()))
        print("By currency:", dict(Counter(d["currency"] or "unknown" for d in out)))
        for d in out[::max(1, len(out) // 20)]:
            print(f"  e.g. {d['off']}% {d['store']} | {d['name'][:80]} | {money(d['price'], d['currency'])} was {money(d['old'], d['currency'])} | {urlsplit(d['image']).hostname}")
    return out
