#!/usr/bin/env python3
"""Static site builder for GetsReview.

Usage:  python build.py          -> writes the finished site into _site/
Content:
  content/posts/*.md   articles (front matter: title, description, category, date, icon, featured)
  content/stores/*.md  store reviews (see "Store reviews" in README.md)
  feeds/               product feeds for the Deals page (see deals.py)
  content/pages/*.md   fixed pages such as About or Privacy (front matter: title, description)
"""
import hashlib
import html
import json
import math
import re
import shutil
from datetime import date, datetime
from email.utils import format_datetime
from pathlib import Path

import markdown
import yaml

from deals import load_deals, mix, money

ROOT = Path(__file__).parent


def asset_version(name):
    """Short content hash so browsers fetch the new file after every change."""
    return hashlib.md5((ROOT / "static/assets" / name).read_bytes()).hexdigest()[:8]


CSS_V = asset_version("style.css")
JS_V = asset_version("main.js")
OUT = ROOT / "_site"
SITE = yaml.safe_load((ROOT / "site.yml").read_text(encoding="utf-8"))
CATS = {c["slug"]: c for c in SITE["categories"]}
YEAR = date.today().year

esc = html.escape


# ---------------------------------------------------------------- content
def read_md(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    meta, body = (yaml.safe_load(m.group(1)), m.group(2)) if m else ({}, text)
    meta["slug"] = meta.get("slug") or path.stem
    md = markdown.Markdown(extensions=["extra", "toc", "sane_lists"],
                           extension_configs={"toc": {"toc_depth": "2"}})
    meta["html"] = md.convert(body)
    meta["toc"] = md.toc_tokens
    words = len(re.findall(r"\w+", body))
    meta["minutes"] = max(1, math.ceil(words / 230))
    d = meta.get("date")
    if isinstance(d, str):
        d = datetime.strptime(d, "%Y-%m-%d").date()
    meta["date"] = d
    if not meta.get("image") and (ROOT / "static/images" / f"{meta['slug']}.jpg").exists():
        meta["image"] = f"/images/{meta['slug']}.jpg"
    if "updated" in meta and isinstance(meta["updated"], str):
        meta["updated"] = datetime.strptime(meta["updated"], "%Y-%m-%d").date()
    return meta


def read_dated(folder):
    """Articles and store reviews, which must say when they were really published."""
    items = [read_md(p) for p in (ROOT / "content" / folder).glob("*.md")]
    for p in items:
        if not p["date"]:
            raise SystemExit(f"{p['slug']}: add the publish date to the front matter, e.g. date: 2026-12-21")
    return items


posts = sorted(read_dated("posts"),
               key=lambda p: (p["date"], p["title"]), reverse=True)
pages = [read_md(p) for p in (ROOT / "content/pages").glob("*.md")]
VERDICTS = {"good": "Good option", "care": "Buy with care", "skip": "Not recommended"}
store_reviews = sorted(read_dated("stores"), key=lambda s: s["name"].lower())
STORE_CATS = {c["slug"]: c for c in SITE["store_categories"]}
for s in store_reviews:
    if s.get("category") not in STORE_CATS:
        raise SystemExit(f"Store {s['slug']}: category must be one of {', '.join(STORE_CATS)}")
    if s.get("verdict") not in VERDICTS:
        raise SystemExit(f"Store {s['slug']}: verdict must be one of {', '.join(VERDICTS)}")
    if s.get("coupons") and not s.get("coupons_checked"):
        raise SystemExit(f"Store {s['slug']}: add coupons_checked, the date the offers were last checked")
for p in posts:
    if p.get("category") not in CATS:
        raise SystemExit(f"Unknown category '{p.get('category')}' in post {p['slug']}")


for p in posts + store_reviews:
    if p.get("updated") and p["updated"] < p["date"]:
        raise SystemExit(f"{p['slug']}: updated is earlier than date")


# Profiles come from `authors` in site.yml; an article without `author` belongs to `default_author`.
AUTHORS = {a["slug"]: a for a in SITE["authors"]}
if SITE["default_author"] not in AUTHORS:
    raise SystemExit(f"site.yml: default_author '{SITE['default_author']}' is not in authors")
for a in AUTHORS.values():
    if a.get("photo") and not (ROOT / "static" / a["photo"].lstrip("/")).exists():
        raise SystemExit(f"Author {a['slug']}: photo static{a['photo']} does not exist")
for p in posts + store_reviews:
    key = p.get("author") or SITE["default_author"]
    if key not in AUTHORS:
        raise SystemExit(f"{p['slug']}: unknown author '{key}', add it to authors in site.yml")
    p["author"] = AUTHORS[key]


# Banner ads. A store our own review says to skip is never advertised.
BANNER_SIZES = {"box": (300, 250), "top": (728, 90), "side": (160, 600)}
_skip = {s["name"].lower() for s in store_reviews if s["verdict"] == "skip"}
BANNERS = [b for b in yaml.safe_load((ROOT / "banners.yml").read_text(encoding="utf-8")) or [] if b["name"].lower() not in _skip]


DEALS = load_deals(ROOT / "feeds", SITE.get("deals") or {})


def fmt_date(d):
    return d.strftime("%b %-d, %Y")


# ---------------------------------------------------------------- layout
LOGO = """<svg class="logo-mark" viewBox="0 0 40 40" aria-hidden="true"><rect width="40" height="40" rx="11" fill="var(--brand)"/><path d="M11 21.5l6 6L29.5 14" fill="none" stroke="#fff" stroke-width="4.2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="31" cy="9" r="4.5" fill="var(--accent)"/></svg>"""

ICONS = {
    "search": '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7" fill="none" stroke="currentColor" stroke-width="2"/><path d="M20 20l-3.5-3.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "bookmark": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-4-6 4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
    "menu": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "close": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
    "arrow": '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
}


def nav_links(active=""):
    def link(u, n, k):
        return f'<a href="{u}"{" aria-current=page" if k == active else ""}>{esc(n)}</a>'
    cats = SITE["categories"]
    on = any(c["slug"] == active for c in cats)
    chevron = ('<svg viewBox="0 0 24 24" width="14" height="14" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" '
               'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    topics = (f'<div class="nav-drop{" is-active" if on else ""}">'
              f'<button type="button" class="nav-drop-btn" aria-expanded="false" aria-haspopup="true">Topics {chevron}</button>'
              f'<div class="nav-drop-menu">{"".join(link("/" + c["slug"] + "/", c["name"], c["slug"]) for c in cats)}</div></div>')
    items = []
    if DEALS:
        items.append(("/deals/", "Deals", "deals"))
    if store_reviews:
        items.append(("/stores/", "Store Reviews", "stores"))
    items.append(("/about/", "About", "about"))
    return topics + "".join(link(*i) for i in items)


def newsletter_form(compact=False):
    action = SITE.get("newsletter_action") or ""
    note = "Free. One email a week. Unsubscribe anytime." if action else \
        "Our newsletter is launching soon — leave your email and we'll be ready."
    return f"""<form class="nl-form{' compact' if compact else ''}" {'action="' + esc(action) + '" method="post" target="_blank"' if action else 'data-pending'}>
  <label class="sr-only" for="nl-{'c' if compact else 'm'}">Email address</label>
  <input id="nl-{'c' if compact else 'm'}" type="email" name="email" required placeholder="you@email.com" autocomplete="email">
  <button type="submit" class="btn btn-accent">Get the weekly tips</button>
  <p class="nl-note">{note}</p>
</form>"""


SOCIAL_ICONS = {
    "facebook": '<path d="M14 8h3V4h-3c-2.8 0-4.5 1.8-4.5 4.6V11H7v4h2.5v9h4v-9h3l.5-4h-3.5V9c0-.6.4-1 1-1z"/>',
    "instagram": '<path d="M12 7.3A4.7 4.7 0 1 0 12 16.7 4.7 4.7 0 0 0 12 7.3zm0 7.7a3 3 0 1 1 0-6 3 3 0 0 1 0 6zm4.9-8.9a1.1 1.1 0 1 0 0 2.2 1.1 1.1 0 0 0 0-2.2zM12 2.5c-2.6 0-2.9 0-3.9.1-3.5.2-5.4 2-5.6 5.6-.1 1-.1 1.3-.1 3.8s0 2.9.1 3.9c.2 3.5 2 5.4 5.6 5.6 1 .1 1.3.1 3.9.1s2.9 0 3.9-.1c3.5-.2 5.4-2 5.6-5.6.1-1 .1-1.3.1-3.9s0-2.8-.1-3.8c-.2-3.5-2-5.4-5.6-5.6-1-.1-1.3-.1-3.9-.1zm0 1.7c2.5 0 2.8 0 3.8.1 2.6.1 3.8 1.3 3.9 3.9.1 1 .1 1.3.1 3.8s0 2.8-.1 3.8c-.1 2.6-1.3 3.8-3.9 3.9-1 .1-1.3.1-3.8.1s-2.8 0-3.8-.1c-2.6-.1-3.8-1.3-3.9-3.9-.1-1-.1-1.3-.1-3.8s0-2.8.1-3.8c.1-2.6 1.3-3.8 3.9-3.9 1-.1 1.3-.1 3.8-.1z"/>',
    "pinterest": '<path d="M12 2a10 10 0 0 0-3.6 19.3c-.1-.8-.2-2 0-2.9l1.2-5s-.3-.6-.3-1.5c0-1.4.8-2.4 1.8-2.4.9 0 1.3.6 1.3 1.4 0 .9-.5 2.1-.8 3.3-.2 1 .5 1.8 1.5 1.8 1.8 0 3.1-1.9 3.1-4.6 0-2.4-1.7-4.1-4.2-4.1-2.9 0-4.5 2.1-4.5 4.4 0 .9.3 1.8.8 2.3.1.1.1.2.1.3l-.3 1.2c0 .2-.2.2-.4.1-1.3-.6-2.1-2.5-2.1-4 0-3.3 2.4-6.3 6.9-6.3 3.6 0 6.4 2.6 6.4 6 0 3.6-2.3 6.5-5.4 6.5-1.1 0-2.1-.6-2.4-1.2l-.7 2.5c-.2.9-.9 2.1-1.3 2.8A10 10 0 1 0 12 2z"/>',
    "tiktok": '<path d="M16.6 2h-3.3v13.3a2.8 2.8 0 1 1-2.8-2.8c.3 0 .6 0 .8.1V9.2a6.1 6.1 0 1 0 5.3 6.1V8.6a7.7 7.7 0 0 0 4.4 1.4V6.7a4.4 4.4 0 0 1-4.4-4.4z"/>',
    "youtube": '<path d="M23 7.2a3 3 0 0 0-2.1-2.1C19 4.6 12 4.6 12 4.6s-7 0-8.9.5A3 3 0 0 0 1 7.2 31 31 0 0 0 .5 12a31 31 0 0 0 .5 4.8 3 3 0 0 0 2.1 2.1c1.9.5 8.9.5 8.9.5s7 0 8.9-.5a3 3 0 0 0 2.1-2.1 31 31 0 0 0 .5-4.8 31 31 0 0 0-.5-4.8zM9.8 15V9l5.8 3-5.8 3z"/>',
    "x": '<path d="M17.8 2.5h3.3l-7.2 8.2 8.5 11.2h-6.6l-5.2-6.8-5.9 6.8H1.4l7.7-8.8L1 2.5h6.8l4.7 6.2 5.3-6.2zm-1.2 17.4h1.8L6.6 4.4H4.7l11.9 15.5z"/>',
}
SOCIAL_LABELS = [("facebook", "Facebook"), ("instagram", "Instagram"), ("pinterest", "Pinterest"),
                 ("tiktok", "TikTok"), ("youtube", "YouTube"), ("x", "X")]


def social_urls():
    soc = SITE.get("social") or {}
    return [(k, label, soc[k]) for k, label in SOCIAL_LABELS if soc.get(k)]


def social_links(cls="social-icons"):
    out = [f'<a href="{esc(u)}" rel="noopener me" target="_blank" aria-label="{label}" title="{label}">'
           f'<svg viewBox="0 0 24 24" width="18" height="18" fill="currentColor" aria-hidden="true">{SOCIAL_ICONS[k]}</svg></a>'
           for k, label, u in social_urls()]
    return f'<div class="{cls}">{"".join(out)}</div>' if out else ""


def layout(title, body, *, description=None, path="/", active="", og_type="website", extra_head="", image=None):
    full_title = title if title == SITE["name"] else f"{title} | {SITE['name']}"
    desc = description or SITE["description"]
    canonical = SITE["url"].rstrip("/") + path
    soc = social_links()
    img_tags = ""
    if image:
        img_url = SITE["url"].rstrip("/") + image
        img_tags = (f'<meta property="og:image" content="{img_url}">\n'
                    '<meta property="og:image:width" content="1200">\n'
                    '<meta property="og:image:height" content="630">\n'
                    f'<meta name="twitter:image" content="{img_url}">\n')
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:site_name" content="{esc(SITE['name'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="{og_type}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="{'summary_large_image' if image else 'summary'}">
{img_tags}
<meta name="theme-color" content="#0f5c4a">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE['name'])}" href="/feed.xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,600;0,700;0,800;1,800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/assets/style.css?v={CSS_V}">
{extra_head}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap header-inner">
    <a class="brand" href="/">{LOGO}<span>Gets<b>Review</b></span></a>
    <nav class="main-nav" id="main-nav" aria-label="Main">{nav_links(active)}</nav>
    <div class="header-actions">
      <a class="icon-btn" href="/search/" aria-label="Search">{ICONS['search']}</a>
      <button class="icon-btn saved-toggle" type="button" aria-label="Saved for later" data-open-saved>{ICONS['bookmark']}<span class="saved-count" hidden>0</span></button>
      <a class="btn btn-small btn-accent hide-sm" href="/#newsletter">Free weekly tips</a>
      <button class="icon-btn menu-toggle" type="button" aria-label="Menu" aria-expanded="false" aria-controls="main-nav">{ICONS['menu']}</button>
    </div>
  </div>
</header>
<main id="main">
{body}
</main>
<aside class="saved-panel" aria-label="Saved for later" hidden>
  <div class="saved-head"><h2>Saved for later</h2><button class="icon-btn" type="button" data-close-saved aria-label="Close">{ICONS['close']}</button></div>
  <ul class="saved-list"></ul>
  <p class="saved-empty">Tap the bookmark on any article to save it here. Saved articles stay on this device.</p>
</aside>
<div class="scrim" hidden data-close-saved></div>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div>
      <a class="brand brand-footer" href="/">{LOGO}<span>Gets<b>Review</b></span></a>
      <p>{esc(SITE['tagline'])}</p>
      {soc}
    </div>
    <div><h3>Topics</h3>{''.join(f'<a href="/{c["slug"]}/">{esc(c["name"])}</a>' for c in SITE['categories'])}{'<a href="/deals/">Deals</a>' if DEALS else ''}{'<a href="/stores/">Store reviews</a>' if store_reviews else ''}</div>
    <div><h3>About</h3><a href="/about/">About us</a><a href="/how-we-review/">How we review</a><a href="/contact/">Contact</a><a href="/feed.xml">RSS feed</a></div>
    <div><h3>Policies</h3><a href="/disclosure/">Advertiser disclosure</a><a href="/privacy/">Privacy policy</a><a href="/terms/">Terms of use</a></div>
  </div>
  <div class="wrap footer-bottom">
    <p>GetsReview may earn a commission when you sign up or buy through some links on this site. It never changes what we say about a product. Content is for general information, not financial advice.</p>
    <p>© {YEAR} {esc(SITE['name'])}. All rights reserved.</p>
  </div>
</footer>
<script src="/assets/main.js?v={JS_V}" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- structured data
def jsonld(data):
    text = json.dumps({"@context": "https://schema.org", **data}).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{text}</script>'


def breadcrumb_ld(*trail):
    """BreadcrumbList for (name, path) pairs from the first level under Home down to the page itself."""
    base = SITE["url"].rstrip("/")
    return jsonld({"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": base + path}
        for i, (name, path) in enumerate((("Home", "/"),) + trail, 1)]})


def author_ld(a):
    data = {"@type": "Organization" if a.get("team") else "Person", "name": a["name"],
            "url": SITE["url"].rstrip("/") + author_path(a)}
    if a.get("photo"):
        data["image"] = SITE["url"].rstrip("/") + a["photo"]
    if a.get("role") and not a.get("team"):
        data["jobTitle"] = a["role"]
    if a.get("links"):
        data["sameAs"] = list(a["links"].values())
    return data


def article_ld(p, path):
    """Article data for a post or store review. dateModified only moves when front matter has `updated`."""
    base = SITE["url"].rstrip("/")
    data = {"@type": "Article", "headline": p["title"], "description": p["description"],
            "datePublished": p["date"].isoformat(), "dateModified": (p.get("updated") or p["date"]).isoformat(),
            "author": author_ld(p["author"]),
            "publisher": {"@type": "Organization", "name": SITE["name"], "url": base + "/"},
            "mainEntityOfPage": base + path}
    if p.get("image"):
        data["image"] = [base + p["image"]]
    return jsonld(data)


# ---------------------------------------------------------------- authors
def author_path(a):
    return f"/authors/{a['slug']}/"


def byline(a):
    return f'<span>By <a href="{author_path(a)}" rel="author">{esc(a["name"])}</a></span>'


def author_avatar(a):
    """The photo if there is one, otherwise the site logo for a team and initials for a person."""
    if a.get("photo"):
        return f'<img class="avatar" src="{esc(a["photo"])}" alt="{esc(a["name"])}" width="160" height="160" loading="lazy">'
    inner = LOGO if a.get("team") else esc("".join(w[0] for w in a["name"].split())[:2].upper())
    return f'<span class="avatar" aria-hidden="true">{inner}</span>'


def author_box(a):
    role = f'<p class="author-role">{esc(a["role"])}</p>' if a.get("role") else ""
    return f"""<aside class="author-box" aria-labelledby="author-h">
      {author_avatar(a)}
      <div>
        <h2 id="author-h">About {esc(a['name'])}</h2>
        {role}
        <p>{esc(a['bio'])}</p>
        <a class="more" href="{author_path(a)}">See all articles {ICONS['arrow']}</a>
      </div>
    </aside>"""


def author_works(a):
    return [p for p in posts if p["author"] is a], [s for s in store_reviews if s["author"] is a]


def active_authors():
    return [a for a in AUTHORS.values() if any(author_works(a))]


def build_redirect(old, new):
    """GitHub Pages has no server redirects, so the old address gets a page that forwards at once."""
    url = SITE["url"].rstrip("/") + new
    write(old.strip("/") + "/index.html", f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>This page has moved</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={new}">
</head>
<body><p>This page has moved to <a href="{new}">{url}</a>.</p></body>
</html>
""")


def build_author(a):
    guides, reviews = author_works(a)
    path = author_path(a)
    links = "".join(f'<a class="chip" href="{esc(u)}" rel="noopener me" target="_blank">{esc(n)}</a>'
                    for n, u in (a.get("links") or {}).items())
    sections = "".join(f"""<section class="wrap section author-works">
  <div class="section-head"><h2>{heading}</h2></div>
  <div class="card-grid">{''.join(card(x) for x in items)}</div>
</section>""" for heading, items, card in (("Guides", guides, post_card), ("Store reviews", reviews, store_review_card)) if items)
    body = f"""
<section class="page-hero">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span>{esc(a['name'])}</span></nav>
    <div class="author-head">
      {author_avatar(a)}
      <div>
        <h1>{esc(a['name'])}</h1>
        {f'<p class="author-role">{esc(a["role"])}</p>' if a.get("role") else ''}
        <p class="lead">{esc(a.get('long_bio') or a['bio'])}</p>
        {f'<div class="author-links">{links}</div>' if links else ''}
        <p><a href="/how-we-review/">How we review</a> · <a href="/contact/">Report a mistake</a></p>
      </div>
    </div>
  </div>
</section>
{sections}"""
    profile = jsonld(
        {"@type": "ProfilePage", "mainEntity": {**author_ld(a), "description": a["bio"]}}) + "\n"
    write(path.strip("/") + "/index.html", layout(a["name"], body, description=a["bio"], path=path,
          extra_head=profile + breadcrumb_ld((a["name"], path))))


# ---------------------------------------------------------------- components
def post_card(p, size=""):
    c = CATS[p["category"]]
    return f"""<article class="card {size}" data-slug="{p['slug']}">
  <a class="card-link" href="/{p['slug']}/">
    {f'<div class="card-art card-img cat-{c["slug"]}"><img src="{p["image"]}" alt="" loading="lazy" width="1200" height="630"></div>' if p.get("image") else f'<div class="card-art cat-{c["slug"]}"></div>'}
    <div class="card-body">
      <span class="eyebrow">{esc(c['name'])}</span>
      <h3>{esc(p['title'])}</h3>
      <p>{esc(p['description'])}</p>
      <span class="meta">{p['minutes']} min read · {fmt_date(p.get('updated') or p['date'])}</span>
    </div>
  </a>
  <button class="save-btn" type="button" aria-label="Save for later" aria-pressed="false"
    data-save='{esc(json.dumps({"slug": p["slug"], "title": p["title"], "cat": c["name"]}))}'>{ICONS['bookmark']}</button>
</article>"""


def help_box():
    return """<section class="help-box" aria-labelledby="help-h">
  <div>
    <h2 id="help-h">Need help with food, rent or bills right now?</h2>
    <p>If money is an emergency today, these free U.S. services can connect you with local help faster than any side hustle.</p>
  </div>
  <ul>
    <li><a href="https://www.211.org/" rel="noopener" target="_blank"><b>211</b> — local help with housing, utilities and food. Call or text 211.</a></li>
    <li><a href="https://www.feedingamerica.org/find-your-local-foodbank" rel="noopener" target="_blank"><b>Feeding America</b> — find your nearest food bank.</a></li>
    <li><a href="https://www.findhelp.org/" rel="noopener" target="_blank"><b>findhelp.org</b> — search free and reduced-cost programs by ZIP code.</a></li>
  </ul>
</section>"""


# ---------------------------------------------------------------- pages
def home_faqs():
    email = SITE["contact_email"]
    faqs = [
        ("What is GetsReview?",
         "GetsReview is a free website with plain-English guides on earning extra money, saving on everyday spending "
         "and finding legit free stuff. We check offers before we recommend them, so you can skip the hype and the scams."),
        ("Is GetsReview free to use?",
         "Yes. Every guide is free to read, with no account, no sign-up and no paywall."),
        ("How does GetsReview make money?",
         "Some links on the site are affiliate links, so we may earn a commission if you sign up or buy through them, "
         "at no extra cost to you. We may also show clearly separated ads. Money never decides what we recommend. "
         'Read our <a href="/disclosure/">Advertiser Disclosure</a> for the details.'),
        ("How do you decide what to recommend?",
         "Before we recommend anything, we check whether it is legitimate, what it really costs, how and when it pays, "
         "the risks and who it actually suits. If something asks for money up front or promises easy riches, we say so. "
         'See <a href="/how-we-review/">How We Review</a>.'),
    ]
    if DEALS:
        faqs.append(("Where do the deals come from?",
                     "The <a href=\"/deals/\">Deals</a> page lists products marked down by stores we partner with through the "
                     "Awin affiliate network. Prices are refreshed every day, but stores can change them at any time, "
                     "so always check the final price on the store's site before you buy."))
    faqs += [
        ("Is GetsReview financial advice?",
         "No. Our guides are general information and a starting point. For big decisions such as debt, taxes or investing, "
         "talk to a qualified professional."),
        ("How up to date are your guides?",
         "Offers and policies change, so every article shows the date it was published or last updated, "
         "and we revisit guides regularly."),
        ("Can I save a guide to read later?",
         "Yes. Tap the bookmark button on any guide. Saved guides are kept in your browser on this device, "
         "and you can open them from the bookmark icon at the top of every page."),
        ("How can I contact GetsReview or suggest a topic?",
         f'Email us at <a href="mailto:{esc(email)}">{esc(email)}</a> or use our <a href="/contact/">Contact</a> page. '
         "We'd love to hear about out-of-date offers, mistakes or money tips you want us to look into."),
    ]
    items = "".join(f"<details class=\"faq-item\"{' open' if i == 0 else ''}><summary>{esc(q)}</summary><div><p>{a}</p></div></details>"
                    for i, (q, a) in enumerate(faqs))
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q,
                          "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in faqs]}
    html_ = f"""<section class="wrap section faq" id="faq">
  <div class="section-head"><h2>Frequently asked questions</h2><p>Quick answers about GetsReview and how it works.</p></div>
  <div class="faq-list">{items}</div>
</section>"""
    return html_, f'<script type="application/ld+json">{json.dumps(ld)}</script>'


def home_deals():
    """Eight deals from different stores, leaving out stores our own review says to skip."""
    skip = {s.get("deals_store") for s in store_reviews if s["verdict"] == "skip"}
    picks, names, images = [], set(), set()
    for d in DEALS:
        # The first three words catch the same product in another shade or pack size.
        product = (d["store"], tuple(re.findall(r"\w+", d["name"].lower())[:3]))
        if d["store"] in skip or product in names or d["image"] in images:
            continue
        names.add(product)
        images.add(d["image"])
        picks.append(d)
    picks = mix(picks, 8)
    if not picks:
        return ""
    print("Home page deals:", "; ".join(f"{d['off']}% {d['store']} | {d['name'][:60]} | {money(d['price'], d['currency'])}" for d in picks))
    return f"""<section class="wrap section home-deals">
  <div class="section-head"><h2>Latest deals</h2><a class="more" href="/deals/">See all deals {ICONS['arrow']}</a></div>
  <div class="deal-grid">{''.join(deal_card(d) for d in picks)}</div>
  <p class="disclosure-note">We may earn a commission if you buy through these links, at no cost to you (<a href="/disclosure/">how we make money</a>). Prices come from the stores and can change. We haven't tested these products.</p>
</section>"""


def banner_urls(b, size):
    """Awin's own click link and image for one banner."""
    creative, group = b[size]
    query = f"s={creative}&v={b['awin_id']}&q={group}&r={SITE['deals']['awin_publisher_id']}"
    return f"https://www.awin1.com/cread.php?{query}", f"https://www.awin1.com/cshow.php?{query}"


def home_banners():
    """Strip of banners that slides sideways; the second copy makes the loop seamless."""
    items = [b for b in BANNERS if b.get("box")]
    if not items:
        return ""

    def strip(copy):
        hidden = ' tabindex="-1"' if copy else ""
        return "".join(
            f'<a href="{esc(link)}" rel="sponsored nofollow noopener" target="_blank"{hidden}>'
            f'<img src="{esc(img)}" alt="{"" if copy else esc(b["name"]) + " ad"}" width="300" height="250" fetchpriority="low"></a>'
            for b in items for link, img in [banner_urls(b, "box")])
    return f"""<section class="promo-strip" aria-label="Partner store ads">
  <div class="wrap promo-head"><h2>From our partner stores</h2><p>Ads. We may earn a commission if you buy. <a href="/disclosure/">How we make money</a></p></div>
  <div class="promo-track"><div class="promo-move" style="--n:{len(items)}"><div class="promo-set">{strip(False)}</div><div class="promo-set" aria-hidden="true">{strip(True)}</div></div></div>
</section>"""


def promo_slot(place, sizes):
    """Empty banner slot. static/assets/main.js fills it with a random banner on each visit.

    sizes: "size" or "wide-screen size|small-screen size".
    """
    return f'<aside class="promo promo-{place}" data-promo="{sizes}" aria-label="Ad"></aside>' if BANNERS else ""


def promo_data():
    if not BANNERS:
        return ""
    data = [{"name": b["name"], **{k: banner_urls(b, k) for k in BANNER_SIZES if b.get(k)}} for b in BANNERS]
    return f'<script type="application/json" id="promo-data">{json.dumps(data)}</script>'


def build_home():
    faq_html, faq_ld = home_faqs()
    by_cat = {s: [p for p in posts if p["category"] == s] for s in CATS}
    start_here = [
        ("I need money fast", "/earn-money/"),
        ("I want to earn from home", "/15-legit-ways-to-make-extra-money-from-home/"),
        ("My bills are too high", "/lower-your-monthly-bills-checklist/"),
        ("I want to spend less on groceries", "/cut-your-grocery-bill/"),
        ("Show me free stuff", "/free-stuff/"),
    ]
    ticker = "".join(f'<a href="/{p["slug"]}/">{esc(p["title"])}</a>' for p in posts[:8])
    grid = ""
    for s, c in CATS.items():
        items = "".join(f'<li><a href="/{p["slug"]}/">{esc(p["title"])}</a></li>' for p in by_cat[s][:5])
        grid += f"""<div class="best-col cat-{s}">
  <h3>{esc(c['name'])}</h3>
  <ol>{items}</ol>
  <a class="more" href="/{s}/">Explore all {esc(c['name'].lower())} {ICONS['arrow']}</a>
</div>"""
    featured = [p for p in posts if p.get("featured")][:1] or posts[:1]
    rest = [p for p in posts if p not in featured][:6]
    body = f"""
<section class="hero">
  <div class="wrap hero-inner">
    <p class="kicker">Earn more · Spend less · Skip the scams</p>
    <h1>Money advice that's been <em>checked</em>, not hyped.</h1>
    <p class="lead">We dig into side hustles, savings tricks and freebies so you know what actually pays off — and what's a waste of your time.</p>
    <div class="start-here" aria-label="Start here">
      <span class="start-label">Start here:</span>
      {''.join(f'<a class="chip" href="{u}">{esc(t)}</a>' for t, u in start_here)}
    </div>
  </div>
  <div class="ticker" aria-label="Featured guides"><span class="ticker-tag">NEW</span><div class="ticker-track"><div class="ticker-move">{ticker}{ticker}</div></div></div>
</section>

<section class="wrap section">
  <div class="section-head"><h2>The best of GetsReview</h2><p>Our most useful guides, sorted by what you're trying to do.</p></div>
  <div class="best-grid">{grid}</div>
</section>

{home_banners()}

{home_deals()}

<section class="promise">
  <div class="wrap promise-inner">
    <div class="promise-intro">
      <h2>How we decide what's worth your time</h2>
      <p>Most "make money" content is written to sell you something. We start from the other side: would we tell a friend to do this?</p>
      <a class="btn btn-ghost" href="/how-we-review/">Read our review process {ICONS['arrow']}</a>
    </div>
    <ul class="pillars">
      <li><b>Checked first</b><span>We look at payout terms, fees, minimums and real user complaints before recommending anything.</span></li>
      <li><b>Red flags called out</b><span>If something asks for money up front or promises easy riches, we say so plainly.</span></li>
      <li><b>Kept current</b><span>Offers change. We revisit guides and show the last-updated date on every article.</span></li>
      <li><b>Clear about money</b><span>Some links earn us a commission. That never decides what we recommend.</span></li>
    </ul>
  </div>
</section>

<section class="wrap section">
  <div class="section-head"><h2>Latest money tips</h2><a class="more" href="/search/">Browse everything {ICONS['arrow']}</a></div>
  <div class="feature-row">{post_card(featured[0], 'card-wide')}</div>
  <div class="card-grid">{''.join(post_card(p) for p in rest)}</div>
</section>

{faq_html}

<section class="newsletter" id="newsletter">
  <div class="wrap nl-inner">
    <div>
      <p class="kicker">Free weekly newsletter</p>
      <h2>One useful money tip in your inbox every week</h2>
      <p>New side hustles worth trying, bills worth renegotiating, freebies worth grabbing. No spam, no hype.</p>
    </div>
    {newsletter_form()}
  </div>
</section>

<div class="wrap section">{help_box()}</div>
"""
    write("index.html", layout(SITE["name"], body, path="/", extra_head=jsonld_site() + "\n" + faq_ld))


def jsonld_site():
    data = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"],
            "potentialAction": {"@type": "SearchAction", "target": SITE["url"] + "/search/?q={q}",
                                "query-input": "required name=q"}}
    org = {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": SITE["url"],
           "sameAs": [u for _, _, u in social_urls()]}
    return f'<script type="application/ld+json">{json.dumps(org)}</script>\n' +  f'<script type="application/ld+json">{json.dumps(data)}</script>'


def build_category(slug, c):
    items = [p for p in posts if p["category"] == slug]
    others = "".join(f'<a class="chip" href="/{o["slug"]}/">{esc(o["name"])}</a>'
                     for o in SITE["categories"] if o["slug"] != slug)
    body = f"""
<section class="page-hero cat-{slug}">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span>{esc(c['name'])}</span></nav>
    <h1>{esc(c['name'])}</h1>
    <p class="lead">{esc(c['blurb'])}</p>
    <p class="count">{len(items)} guide{'s' if len(items) != 1 else ''}</p>
  </div>
</section>
<section class="wrap section">
  <div class="card-grid">{''.join(post_card(p) for p in items) or '<p>New guides are on the way.</p>'}</div>
  <div class="other-cats"><span>More topics:</span>{others}</div>
</section>"""
    write(f"{slug}/index.html", layout(c["name"], body, description=c["blurb"], path=f"/{slug}/", active=slug,
          extra_head=breadcrumb_ld((c["name"], f"/{slug}/"))))


def toc_html(tokens):
    if len(tokens) < 3:
        return ""
    lis = "".join(f'<li><a href="#{t["id"]}">{t["name"]}</a></li>' for t in tokens)
    return f'<details class="toc" open><summary>In this guide</summary><ol>{lis}</ol></details>'


def build_post(p):
    c = CATS[p["category"]]
    related = [q for q in posts if q["category"] == p["category"] and q is not p][:3]
    if len(related) < 3:
        related += [q for q in posts if q is not p and q not in related][:3 - len(related)]
    updated = p.get("updated")
    date_line = f"Updated {fmt_date(updated)}" if updated else f"Published {fmt_date(p['date'])}"
    body = f"""
{promo_slot("top", "top")}
<article class="post">
  <header class="post-head cat-{c['slug']}">
    <div class="wrap narrow">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/{c['slug']}/">{esc(c['name'])}</a></nav>
      <h1>{esc(p['title'])}</h1>
      <p class="lead">{esc(p['description'])}</p>
      <div class="post-meta">
        {byline(p["author"])}<span>{date_line}</span><span>{p['minutes']} min read</span>
        <button class="save-btn save-inline" type="button" aria-pressed="false"
          data-save='{esc(json.dumps({"slug": p["slug"], "title": p["title"], "cat": c["name"]}))}'>{ICONS['bookmark']}<span>Save</span></button>
      </div>
    </div>
  </header>
  <div class="post-layout">
  {promo_slot("left", "side")}
  <div class="wrap narrow post-body">
    {f'<figure class="post-cover"><img src="{p["image"]}" alt="{esc(p.get("image_alt") or p["title"])}" width="1200" height="630">{f'<figcaption>Photo via <a href="{esc(p["image_source"])}" rel="noopener" target="_blank">{esc(p.get("image_credit") or "Pexels")}</a></figcaption>' if p.get("image_source") else ''}</figure>' if p.get("image") else ''}
    <p class="disclosure-note">Some links may earn us a commission at no cost to you. <a href="/disclosure/">How we make money</a>.</p>
    {toc_html(p['toc'])}
    <div class="prose">{p['html']}</div>
    {author_box(p['author'])}
    <aside class="post-nl">
      <h2>Liked this? Get one tip like it every week.</h2>
      {newsletter_form(compact=True)}
    </aside>
  </div>
  {promo_slot("right", "side|box")}
  </div>
</article>
{promo_data()}
<section class="wrap section">
  <div class="section-head"><h2>Keep reading</h2></div>
  <div class="card-grid">{''.join(post_card(q) for q in related)}</div>
</section>"""
    write(f"{p['slug']}/index.html", layout(p["title"], body, description=p["description"],
          path=f"/{p['slug']}/", active=c["slug"], og_type="article",
          extra_head=article_ld(p, f"/{p['slug']}/") + "\n" + breadcrumb_ld((c["name"], f"/{c['slug']}/"), (p["title"], f"/{p['slug']}/")),
          image=p.get("image")))


def build_page(p):
    body = f"""
<section class="page-hero">
  <div class="wrap narrow"><h1>{esc(p['title'])}</h1>{f'<p class="lead">{esc(p["description"])}</p>' if p.get('description') else ''}</div>
</section>
<div class="wrap narrow post-body"><div class="prose">{p['html']}</div></div>"""
    write(f"{p['slug']}/index.html", layout(p["title"], body, description=p.get("description"),
          path=f"/{p['slug']}/", active=p["slug"]))


def deal_card(d):       # static/assets/main.js draws the same card for search results
    ends = f'<span class="deal-ends">Ends {fmt_date(d["ends"])}</span>' if d["ends"] else ""
    return f"""<article class="deal">
  <a href="{esc(d['link'])}" rel="sponsored nofollow noopener" target="_blank">
    <div class="deal-img"><img src="{esc(d['image'])}" alt="" loading="lazy" referrerpolicy="no-referrer"><span class="deal-off">{d['off']}% off</span></div>
    <div class="deal-body">
      <span class="eyebrow">{esc(d['store'])}</span>
      <h3>{esc(d['name'])}</h3>
      <p class="deal-price"><b>{money(d['price'], d['currency'])}</b> <s><span class="sr-only">Was </span>{money(d['old'], d['currency'])}</s></p>
      {ends}
      <span class="deal-go">See it at the store {ICONS['arrow']}</span>
    </div>
  </a>
</article>"""


def deal_json(deals):
    return json.dumps([[d["name"], d["store"], d["off"], d["price"], money(d["price"], d["currency"]),
                        money(d["old"], d["currency"]), d["link"], d["image"],
                        fmt_date(d["ends"]) if d["ends"] else ""] for d in deals],
                      ensure_ascii=False, separators=(",", ":"))


def deal_page(path, title, lead, content, *, store=None, heading=None, index=True):
    body = f"""
<section class="page-hero">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / {f'<a href="/deals/">Deals</a> / <span>{esc(store)}</span>' if store else '<span>Deals</span>'}</nav>
    <h1>{esc(heading or title)}</h1>
    <p class="lead">{esc(lead)}</p>
  </div>
</section>
<section class="wrap section deals">
  <p class="disclosure-note">We may earn a commission if you buy through these links, at no cost to you (<a href="/disclosure/">how we make money</a>). Prices and discounts come from the stores and can change at any time, so check them before you pay. We haven't tested these products.</p>
  {content}
</section>"""
    write(path.strip("/") + "/index.html", layout(title, body, description=lead, path=path, active="deals",
          extra_head=breadcrumb_ld(("Deals", "/deals/"), *([(store, path)] if store else [])) if index else '<meta name="robots" content="noindex,follow">'))


def pager(base, n, last):
    """Links to the first, last and neighbouring pages."""
    if last == 1:
        return ""
    url = lambda k: base if k == 1 else f"{base}{k}/"
    out, before = [], 0
    for k in sorted({1, last, *range(max(1, n - 1), min(last, n + 1) + 1)}):
        if k - before > 1:
            out.append("<span>…</span>")
        out.append(f'<a href="{url(k)}" aria-label="Page {k}"{" aria-current=page" if k == n else ""}>{k}</a>')
        before = k
    prev = f'<a href="{url(n - 1)}" rel="prev">Previous</a>' if n > 1 else ""
    nxt = f'<a href="{url(n + 1)}" rel="next">Next</a>' if n < last else ""
    return f'<nav class="pager" aria-label="Pages">{prev}{"".join(out)}{nxt}</nav>'


def deal_stores():
    """[(slug, name, deals)] with the largest stores first."""
    groups = {}
    for d in DEALS:
        groups.setdefault(d["store"], []).append(d)
    out, used = [], set()
    for name, items in sorted(groups.items(), key=lambda x: (-len(x[1]), x[0].lower())):
        base = slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "store"
        k = 2
        while slug in used:
            slug, k = f"{base}-{k}", k + 1
        used.add(slug)
        out.append((slug, name, items))
    return out


def deal_browser(src, first, count, sort=False):
    """Search box over the ready-made list; the full data is only fetched when someone uses it."""
    order = """<label>Sort by<select class="deal-sort"><option value="off">Biggest discount</option>
      <option value="low">Price: low to high</option><option value="high">Price: high to low</option></select></label>""" if sort else ""
    return f"""<div class="deal-browser" data-src="{src}">
  <form class="deal-filters" onsubmit="return false">
    <label>Find a product<input type="search" class="deal-q" placeholder="Search {count:,} deals" autocomplete="off"></label>{order}
  </form>
  <p class="deal-status" aria-live="polite"></p>
  <div class="deal-results" hidden><div class="deal-grid"></div>
    <p class="deal-more"><button type="button" class="btn btn-accent">Show more deals</button></p></div>
  <div class="deal-first">{first}</div>
</div>"""


def build_deals():
    lead = "Products marked down by the stores we partner with, with the current price, the original price and the discount side by side."
    if not DEALS:
        deal_page("/deals/", "Deals", lead, '<p>There are no deals to show right now. In the meantime, our <a href="/save-money/">money-saving guides</a> are a good place to start.</p>', index=False)
        return
    size = max(1, (SITE.get("deals") or {}).get("per_page", 48))
    stores = deal_stores()
    write("deals/all.json", deal_json(DEALS))
    cards = "".join(f"""<a class="store-card" href="/deals/{slug}/"><b>{esc(name)}</b>
      <span>{len(items):,} deal{'s' if len(items) != 1 else ''}, up to {items[0]['off']}% off</span></a>""" for slug, name, items in stores)
    first = f"""<h2>Shop by store</h2><div class="store-grid">{cards}</div>
    <h2>Biggest discounts</h2><div class="deal-grid">{''.join(deal_card(d) for d in mix(DEALS, 24))}</div>"""
    deal_page("/deals/", "Deals", lead, deal_browser("/deals/all.json", first, len(DEALS)))
    reviews = {s.get("deals_store"): s for s in store_reviews}
    for slug, name, items in stores:
        review = f'<p class="deal-review"><a href="/stores/{reviews[name]["slug"]}/">Read our {esc(reviews[name]["name"])} review</a> before you buy: shipping, returns and customer feedback.</p>' if name in reviews else ""
        base, last = f"/deals/{slug}/", math.ceil(len(items) / size)
        write(f"deals/{slug}/all.json", deal_json(items))
        one_currency = len({d["currency"] for d in items}) == 1
        for n in range(1, last + 1):
            grid = f'<div class="deal-grid">{"".join(deal_card(d) for d in items[(n - 1) * size:n * size])}</div>{pager(base, n, last)}'
            deal_page(base if n == 1 else f"{base}{n}/",
                      f"{name} Deals" + (f", Page {n}" if n > 1 else ""),
                      f"{len(items):,} {name} product{'s' if len(items) != 1 else ''} on sale, up to {items[0]['off']}% off the original price.",
                      review + deal_browser(f"{base}all.json", grid, len(items), sort=one_currency),
                      heading=f"{name} deals", index=n == 1,
                      store=name)


# ---------------------------------------------------------------- store reviews
def verdict_tag(s):
    return f'<span class="verdict verdict-{s["verdict"]}">{esc(s.get("verdict_label") or VERDICTS[s["verdict"]])}</span>'


def trust_text(s):
    t = s.get("trustpilot")
    return f'{t["score"]} out of 5 from {t["reviews"]:,} reviews' if t else "Not enough reviews"


def store_review_card(s):
    return f"""<article class="card">
  <a class="card-link" href="/stores/{s['slug']}/">
    {f'<div class="card-art card-img"><img src="{s["image"]}" alt="" loading="lazy" width="1200" height="630"></div>' if s.get("image") else ''}
    <div class="card-body">
      {verdict_tag(s)}
      <h3>{esc(s['name'])}</h3>
      <p>{esc(s['summary'])}</p>
      <span class="meta">{esc(s['sells'])}</span>
    </div>
  </a>
</article>"""


def build_store_index():
    lead = "What to know before you order: who runs the store, what shipping and returns really cost, and what customers say."
    ranked = sorted(store_reviews, key=lambda s: list(VERDICTS).index(s["verdict"]))
    groups = [(c, [s for s in ranked if s["category"] == slug]) for slug, c in STORE_CATS.items()]
    groups = [(c, items) for c, items in groups if items]
    chips = f'<a class="chip" href="#all-stores" data-cat="">All stores <span>{len(ranked)}</span></a>' + "".join(
        f'<a class="chip" href="#{c["slug"]}" data-cat="{c["slug"]}">{esc(c["name"])} <span>{len(items)}</span></a>' for c, items in groups)
    sections = "".join(f"""<section class="store-group" id="{c['slug']}" data-cat="{c['slug']}" aria-labelledby="{c['slug']}-h">
    <div class="store-group-head"><h2 id="{c['slug']}-h">{esc(c['name'])}</h2><p>{esc(c['blurb'])}</p></div>
    <div class="card-grid">{''.join(store_review_card(s) for s in items)}</div>
  </section>""" for c, items in groups)
    rows = "".join(f"""<tr data-cat="{s['category']}"><th scope="row"><a href="/stores/{s['slug']}/">{esc(s['name'])}</a></th><td>{verdict_tag(s)}</td>
      <td>{esc(s['facts'].get('Returns', ''))}</td><td>{trust_text(s)}</td></tr>""" for s in ranked)
    body = f"""
<section class="page-hero cat-store-guides">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span>Store Reviews</span></nav>
    <h1>Store Reviews</h1>
    <p class="lead">{esc(lead)}</p>
    <p class="count">{len(store_reviews)} store{'s' if len(store_reviews) != 1 else ''}</p>
  </div>
</section>
<section class="wrap section">
  <nav class="store-cats" id="all-stores" aria-label="Store categories">{chips}</nav>
  {sections}
  <h2 class="store-h">Compare the stores</h2>
  <div class="table-scroll" tabindex="0" role="region" aria-label="Store comparison"><table class="store-table">
    <thead><tr><th scope="col">Store</th><th scope="col">Our view</th><th scope="col">Returns</th><th scope="col">Trustpilot score</th></tr></thead>
    <tbody>{rows}</tbody></table></div>
  <div class="store-method">
    <h2 id="how-we-review-stores">How we review stores</h2>
    <p>We read each store's shipping, return and warranty terms, look up who runs it, and check independent customer reviews. We list our sources on every page. Unless a review says so, we haven't placed an order ourselves, and we don't give star ratings of our own.</p>
    <p>We may earn a commission from some of these stores. That doesn't change our view, and we don't put a shop button on stores we don't recommend. <a href="/disclosure/">How we make money</a>.</p>
  </div>
</section>"""
    write("stores/index.html", layout("Store Reviews", body, description=lead, path="/stores/", active="stores",
          extra_head=breadcrumb_ld(("Store Reviews", "/stores/"))))


# Shown beside every store review. Only list what is really done for all of them.
REVIEW_STEPS = [
    ("Look up the store", "We look for who runs the store, where it's based and where it ships from."),
    ("Read the policies", "We start with the store's own shipping and return pages. Where we relied on another site, it's listed under Sources."),
    ("Check buyer reviews", "We look at the store's Trustpilot score, how many reviews it rests on, and what buyers praise or complain about most."),
    ("Give our view", "We weigh it all up as a good option, buy with care or not recommended. Stores we don't recommend get no shop button."),
]


def review_panel(s):
    """Who reviews, the review steps and real dates, beside a store review."""
    team = AUTHORS["team"]
    steps = "".join(f"""<li><details name="review-step"><summary>{esc(name)}</summary><p>{esc(text)}</p></details></li>"""
                    for name, text in REVIEW_STEPS)
    dates = [("Last updated" if s.get("updated") else "Published", fmt_date(s.get("updated") or s["date"]))]
    if s.get("trustpilot"):
        dates.append(("Trustpilot checked", s["trustpilot"]["checked"]))
    rows = "".join(f"<div><dt>{k}</dt><dd>{esc(v)}</dd></div>" for k, v in dates)
    return f"""<aside class="review-panel" aria-labelledby="review-h">
      <h2 id="review-h">How we review</h2>
      <a class="review-author" href="/about/">{author_avatar(team)}<b>{esc(team['name'])}</b></a>
      <h3>Our {len(REVIEW_STEPS)}-step process</h3>
      <ol class="review-steps">{steps}</ol>
      <dl class="review-dates">{rows}</dl>
      <p>We haven't test-bought from this store. <a href="/stores/#how-we-review-stores">More on our store reviews</a></p>
    </aside>"""


def coupon_block(s, link):
    """The first current offer from front matter `coupons`. Hidden without one, once it ends, or for stores we say to skip."""
    today = datetime.now().date()
    offers = [c for c in s.get("coupons") or [] if not c.get("ends") or c["ends"] >= today]
    if not offers or not link:
        return ""
    rows = ""
    for c in offers[:1]:
        code = f'<button class="coupon-code" type="button" data-code="{esc(str(c["code"]))}"><b>{esc(str(c["code"]))}</b><span aria-live="polite">Copy</span></button>' if c.get("code") else '<span class="coupon-nocode">No code needed</span>'
        note = " ".join(x for x in (c.get("note"), f'Ends {fmt_date(c["ends"])}.' if c.get("ends") else "") if x)
        rows += f"""<li><div><b>{esc(c['offer'])}</b>{f'<p>{esc(note)}</p>' if note else ''}</div>
        <div class="coupon-act">{code}<a class="btn btn-accent btn-small" href="{esc(link)}" rel="sponsored nofollow noopener" target="_blank">Shop this offer</a></div></li>"""
    return f"""<section class="coupons" aria-labelledby="coupons-h">
      <h2 id="coupons-h">{esc(s['name'])} coupon</h2>
      <ul>{rows}</ul>
      <p class="coupon-note">Checked on {fmt_date(s['coupons_checked'])}. We haven't tested it at checkout, and the store can change or end it at any time.</p>
    </section>"""


def build_store_review(s):
    path = f"/stores/{s['slug']}/"
    changed = s.get("updated") or s["date"]
    date_line = f"{'Updated' if s.get('updated') else 'Published'} {fmt_date(changed)}"
    facts = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(str(v))}</dd></div>" for k, v in s["facts"].items())
    t = s.get("trustpilot")
    if t:
        facts += f'<div><dt>Trustpilot</dt><dd><a href="{esc(t["url"])}" rel="nofollow noopener" target="_blank">{trust_text(s)}</a> ({esc(t["checked"])})</dd></div>'
    lists = "".join(f'<div class="pc pc-{k}"><h2>{h}</h2><ul>{"".join(f"<li>{esc(x)}</li>" for x in s[k])}</ul></div>'
                    for k, h in (("pros", "What we like"), ("cons", "What to watch")))
    sources = "".join(f'<li><a href="{esc(u)}" rel="nofollow noopener" target="_blank">{esc(n)}</a></li>' for n, u in s["sources"])
    shop = link = ""
    if s["verdict"] != "skip" and s.get("awin_id"):
        link = f"https://www.awin1.com/awclick.php?mid={s['awin_id']}&id={SITE['deals']['awin_publisher_id']}"
        shop = f'<a class="btn btn-accent" href="{esc(link)}" rel="sponsored nofollow noopener" target="_blank">Visit {esc(s["name"])}</a>'
    deals = ""
    match = next((x for x in deal_stores() if x[1] == s.get("deals_store")), None)
    if match and s["verdict"] != "skip":
        slug, _, items = match
        deals = f"""<section class="wrap section store-deals">
  <div class="section-head"><h2>{esc(s['name'])} deals today</h2><a class="more" href="/deals/{slug}/">See all {len(items):,} deals {ICONS['arrow']}</a></div>
  <div class="deal-grid">{''.join(deal_card(d) for d in items[:4])}</div>
</section>"""
    others = [o for o in store_reviews if o is not s]
    others.sort(key=lambda o: (o["category"] != s["category"], list(VERDICTS).index(o["verdict"])))
    body = f"""
{promo_slot("top", "top")}
<article class="post">
  <header class="post-head cat-store-guides">
    <div class="wrap">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/stores/">Store Reviews</a> / <a href="/stores/#{s['category']}">{esc(STORE_CATS[s['category']]['name'])}</a></nav>
      <h1>{esc(s['title'])}</h1>
      <div class="post-meta">{byline(s["author"])}<span>{date_line}</span><span>{s['minutes']} min read</span></div>
    </div>
  </header>
  <div class="wrap post-body store-layout">
    <div class="store-main">
    <div class="store-verdict">
      {verdict_tag(s)}
      <p>{esc(s['summary'])}</p>
      {shop}
    </div>
    <p class="disclosure-note">We haven't ordered from this store. This review is based on its published policies and on customer reviews. Some links may earn us a commission at no cost to you. <a href="/disclosure/">How we make money</a>.</p>
    {coupon_block(s, link)}
    {f'<figure class="post-cover"><img src="{s["image"]}" alt="{esc(s.get("image_alt") or "")}" width="1200" height="630"><figcaption>Stock photo via <a href="{esc(s["image_source"])}" rel="noopener" target="_blank">{esc(s.get("image_credit") or "Pexels")}</a>, not the store itself</figcaption></figure>' if s.get("image") and s.get("image_source") else ''}
    <dl class="store-facts">{facts}</dl>
    <div class="pros-cons">{lists}</div>
    <div class="prose">{s['html']}
      <h2>Sources</h2><ul>{sources}</ul>
      <p>Policies and scores change. Check the store's own pages before you order, and <a href="/contact/">tell us</a> if something here is out of date.</p>
    </div>
    {author_box(s['author'])}
    </div>
    <div class="store-side">{review_panel(s)}{promo_slot("left", "box")}</div>
    {promo_slot("right", "side|box")}
  </div>
</article>
{promo_data()}
{deals}
<section class="wrap section">
  <div class="section-head"><h2>More store reviews</h2><a class="more" href="/stores/">See all {ICONS['arrow']}</a></div>
  <div class="card-grid">{''.join(store_review_card(o) for o in others[:3])}</div>
</section>"""
    write(path.strip("/") + "/index.html", layout(s["title"], body, description=s["description"], path=path, active="stores",
          og_type="article", image=s.get("image"),
          extra_head=article_ld(s, path) + "\n" + breadcrumb_ld(("Store Reviews", "/stores/"), (s["title"], path))))


def build_search():
    index = [{"slug": p["slug"], "title": p["title"], "description": p["description"],
              "cat": CATS[p["category"]]["name"],
              "minutes": p["minutes"],
              "text": re.sub(r"<[^>]+>", " ", p["html"])[:4000]} for p in posts]
    index += [{"slug": s["slug"], "url": f"/stores/{s['slug']}/", "title": s["title"], "description": s["description"],
               "cat": "Store Reviews", "minutes": s["minutes"],
               "text": re.sub(r"<[^>]+>", " ", s["html"])[:4000]} for s in store_reviews]
    write("search-index.json", json.dumps(index, ensure_ascii=False))
    body = f"""
<section class="page-hero">
  <div class="wrap narrow">
    <h1>Search GetsReview</h1>
    <form class="search-form" role="search" onsubmit="return false">
      <label class="sr-only" for="q">Search articles</label>
      <input id="q" type="search" placeholder="Try “surveys”, “groceries” or “free books”" autocomplete="off" autofocus>
    </form>
  </div>
</section>
<section class="wrap narrow section"><p class="search-status" aria-live="polite"></p><div class="search-results"></div></section>"""
    write("search/index.html", layout("Search", body, path="/search/"))


def build_404():
    body = f"""
<section class="page-hero"><div class="wrap narrow">
  <h1>We couldn't find that page</h1>
  <p class="lead">It may have moved. Try a search, or start with one of our topics.</p>
  <div class="start-here">{''.join(f'<a class="chip" href="/{c["slug"]}/">{esc(c["name"])}</a>' for c in SITE['categories'])}</div>
  <p><a class="btn btn-accent" href="/search/">Search the site</a></p>
</div></section>"""
    write("404.html", layout("Page not found", body, path="/404.html"))


def build_feeds():
    base = SITE["url"].rstrip("/")
    urls = ["/"] + [f"/{s}/" for s in CATS] + (["/deals/"] + [f"/deals/{x[0]}/" for x in deal_stores()] if DEALS else []) + (["/stores/"] + [f"/stores/{s['slug']}/" for s in store_reviews] if store_reviews else []) + [f"/{p['slug']}/" for p in pages] + [f"/{p['slug']}/" for p in posts] + [author_path(a) for a in active_authors()]
    sm = "".join(f"<url><loc>{base}{u}</loc></url>" for u in urls)
    write("sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    items = ""
    for p in posts[:20]:
        dt = datetime.combine(p["date"], datetime.min.time()).astimezone()
        items += (f"<item><title>{esc(p['title'])}</title><link>{base}/{p['slug']}/</link>"
                  f"<guid>{base}/{p['slug']}/</guid><pubDate>{format_datetime(dt)}</pubDate>"
                  f"<description>{esc(p['description'])}</description></item>")
    write("feed.xml", f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
          f"<title>{esc(SITE['name'])}</title><link>{base}/</link><description>{esc(SITE['description'])}</description>"
          f"{items}</channel></rss>")
    write("CNAME", SITE["domain"] + "\n")
    write(".nojekyll", "")


def write(rel, text):
    f = OUT / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(text, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(ROOT / "static", OUT)
    build_home()
    for s, c in CATS.items():
        build_category(s, c)
    for p in posts:
        build_post(p)
    for p in pages:
        build_page(p)
    build_deals()
    if store_reviews:
        build_store_index()
    for s in store_reviews:
        build_store_review(s)
    for a in active_authors():
        build_author(a)
        for old in a.get("old_slugs") or []:
            build_redirect(f"/authors/{old}/", author_path(a))
    build_search()
    build_404()
    build_feeds()
    print(f"Built {len(posts)} articles, {len(store_reviews)} store reviews, {len(pages)} pages, {len(DEALS)} deals -> {OUT}")


if __name__ == "__main__":
    main()
