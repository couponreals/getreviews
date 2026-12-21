#!/usr/bin/env python3
"""Static site builder for GetsReview.

Usage:  python build.py          -> writes the finished site into _site/
Content:
  content/posts/*.md   articles (front matter: title, description, category, date, icon, featured)
  content/pages/*.md   fixed pages such as About or Privacy (front matter: title, description)
"""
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

ROOT = Path(__file__).parent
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
    meta["date"] = d or date.today()
    if not meta.get("image") and (ROOT / "static/images" / f"{meta['slug']}.jpg").exists():
        meta["image"] = f"/images/{meta['slug']}.jpg"
    if "updated" in meta and isinstance(meta["updated"], str):
        meta["updated"] = datetime.strptime(meta["updated"], "%Y-%m-%d").date()
    return meta


posts = sorted((read_md(p) for p in (ROOT / "content/posts").glob("*.md")),
               key=lambda p: (p["date"], p["title"]), reverse=True)
pages = [read_md(p) for p in (ROOT / "content/pages").glob("*.md")]
for p in posts:
    if p.get("category") not in CATS:
        raise SystemExit(f"Unknown category '{p.get('category')}' in post {p['slug']}")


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
    items = [(f"/{c['slug']}/", c["name"], c["slug"]) for c in SITE["categories"]]
    items.append(("/about/", "About", "about"))
    return "".join(
        f'<a href="{u}"{" aria-current=page" if k == active else ""}>{esc(n)}</a>'
        for u, n, k in items)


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


def social_links():
    out = []
    for k, label in [("pinterest", "Pinterest"), ("facebook", "Facebook"),
                     ("instagram", "Instagram"), ("x", "X")]:
        u = SITE.get("social", {}).get(k)
        if u:
            out.append(f'<a href="{esc(u)}" rel="noopener" target="_blank">{label}</a>')
    return " · ".join(out)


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
<link rel="stylesheet" href="/assets/style.css">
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
      {f'<p class="footer-social">{soc}</p>' if soc else ''}
    </div>
    <div><h3>Topics</h3>{''.join(f'<a href="/{c["slug"]}/">{esc(c["name"])}</a>' for c in SITE['categories'])}</div>
    <div><h3>About</h3><a href="/about/">About us</a><a href="/how-we-review/">How we review</a><a href="/contact/">Contact</a><a href="/feed.xml">RSS feed</a></div>
    <div><h3>Policies</h3><a href="/disclosure/">Advertiser disclosure</a><a href="/privacy/">Privacy policy</a><a href="/terms/">Terms of use</a></div>
  </div>
  <div class="wrap footer-bottom">
    <p>GetsReview may earn a commission when you sign up or buy through some links on this site. It never changes what we say about a product. Content is for general information, not financial advice.</p>
    <p>© {YEAR} {esc(SITE['name'])}. All rights reserved.</p>
  </div>
</footer>
<script src="/assets/main.js" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- components
def post_card(p, size=""):
    c = CATS[p["category"]]
    return f"""<article class="card {size}" data-slug="{p['slug']}">
  <a class="card-link" href="/{p['slug']}/">
    {f'<div class="card-art card-img cat-{c["slug"]}"><img src="{p["image"]}" alt="" loading="lazy" width="1200" height="630"></div>' if p.get("image") else f'<div class="card-art cat-{c["slug"]}"><span>{p.get("icon") or c["icon"]}</span></div>'}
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
def build_home():
    by_cat = {s: [p for p in posts if p["category"] == s] for s in CATS}
    start_here = [
        ("💸", "I need money fast", "/earn-money/"),
        ("🏠", "I want to earn from home", "/15-legit-ways-to-make-extra-money-from-home/"),
        ("🧾", "My bills are too high", "/lower-your-monthly-bills-checklist/"),
        ("🛒", "I want to spend less on groceries", "/cut-your-grocery-bill/"),
        ("🎁", "Show me free stuff", "/free-stuff/"),
    ]
    ticker = "".join(f'<a href="/{p["slug"]}/">{p.get("icon") or CATS[p["category"]]["icon"]} {esc(p["title"])}</a>' for p in posts[:8])
    grid = ""
    for s, c in CATS.items():
        items = "".join(f'<li><a href="/{p["slug"]}/">{esc(p["title"])}</a></li>' for p in by_cat[s][:5])
        grid += f"""<div class="best-col cat-{s}">
  <h3><span class="best-icon">{c['icon']}</span>{esc(c['name'])}</h3>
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
      {''.join(f'<a class="chip" href="{u}"><span>{i}</span>{esc(t)}</a>' for i, t, u in start_here)}
    </div>
  </div>
  <div class="ticker" aria-label="Featured guides"><span class="ticker-tag">NEW</span><div class="ticker-track"><div class="ticker-move">{ticker}{ticker}</div></div></div>
</section>

<section class="wrap section">
  <div class="section-head"><h2>The best of GetsReview</h2><p>Our most useful guides, sorted by what you're trying to do.</p></div>
  <div class="best-grid">{grid}</div>
</section>

<section class="promise">
  <div class="wrap promise-inner">
    <div class="promise-intro">
      <h2>How we decide what's worth your time</h2>
      <p>Most "make money" content is written to sell you something. We start from the other side: would we tell a friend to do this?</p>
      <a class="btn btn-ghost" href="/how-we-review/">Read our review process {ICONS['arrow']}</a>
    </div>
    <ul class="pillars">
      <li><b>🔍 Checked first</b><span>We look at payout terms, fees, minimums and real user complaints before recommending anything.</span></li>
      <li><b>🚩 Red flags called out</b><span>If something asks for money up front or promises easy riches, we say so plainly.</span></li>
      <li><b>🔄 Kept current</b><span>Offers change. We revisit guides and show the last-updated date on every article.</span></li>
      <li><b>🤝 Clear about money</b><span>Some links earn us a commission. That never decides what we recommend.</span></li>
    </ul>
  </div>
</section>

<section class="wrap section">
  <div class="section-head"><h2>Latest money tips</h2><a class="more" href="/search/">Browse everything {ICONS['arrow']}</a></div>
  <div class="feature-row">{post_card(featured[0], 'card-wide')}</div>
  <div class="card-grid">{''.join(post_card(p) for p in rest)}</div>
</section>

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
    write("index.html", layout(SITE["name"], body, path="/", extra_head=jsonld_site()))


def jsonld_site():
    data = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"],
            "potentialAction": {"@type": "SearchAction", "target": SITE["url"] + "/search/?q={q}",
                                "query-input": "required name=q"}}
    return f'<script type="application/ld+json">{json.dumps(data)}</script>'


def build_category(slug, c):
    items = [p for p in posts if p["category"] == slug]
    others = "".join(f'<a class="chip" href="/{o["slug"]}/"><span>{o["icon"]}</span>{esc(o["name"])}</a>'
                     for o in SITE["categories"] if o["slug"] != slug)
    body = f"""
<section class="page-hero cat-{slug}">
  <div class="wrap">
    <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <span>{esc(c['name'])}</span></nav>
    <h1><span class="hero-icon">{c['icon']}</span>{esc(c['name'])}</h1>
    <p class="lead">{esc(c['blurb'])}</p>
    <p class="count">{len(items)} guide{'s' if len(items) != 1 else ''}</p>
  </div>
</section>
<section class="wrap section">
  <div class="card-grid">{''.join(post_card(p) for p in items) or '<p>New guides are on the way.</p>'}</div>
  <div class="other-cats"><span>More topics:</span>{others}</div>
</section>"""
    write(f"{slug}/index.html", layout(c["name"], body, description=c["blurb"], path=f"/{slug}/", active=slug))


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
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": p["title"],
          "description": p["description"], "datePublished": p["date"].isoformat(),
          "dateModified": (updated or p["date"]).isoformat(),
          "author": {"@type": "Organization", "name": SITE["name"]},
          "publisher": {"@type": "Organization", "name": SITE["name"]},
          "mainEntityOfPage": f"{SITE['url']}/{p['slug']}/"}
    if p.get("image"):
        ld["image"] = SITE["url"].rstrip("/") + p["image"]
    body = f"""
<article class="post">
  <header class="post-head cat-{c['slug']}">
    <div class="wrap narrow">
      <nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/{c['slug']}/">{esc(c['name'])}</a></nav>
      <h1>{esc(p['title'])}</h1>
      <p class="lead">{esc(p['description'])}</p>
      <div class="post-meta">
        <span>By the GetsReview team</span><span>{date_line}</span><span>{p['minutes']} min read</span>
        <button class="save-btn save-inline" type="button" aria-pressed="false"
          data-save='{esc(json.dumps({"slug": p["slug"], "title": p["title"], "cat": c["name"]}))}'>{ICONS['bookmark']}<span>Save</span></button>
      </div>
    </div>
  </header>
  <div class="wrap narrow post-body">
    {f'<figure class="post-cover"><img src="{p["image"]}" alt="{esc(p.get("image_alt") or p["title"])}" width="1200" height="630"></figure>' if p.get("image") else ''}
    <p class="disclosure-note">Some links may earn us a commission at no cost to you. <a href="/disclosure/">How we make money</a>.</p>
    {toc_html(p['toc'])}
    <div class="prose">{p['html']}</div>
    <aside class="post-nl">
      <h2>Liked this? Get one tip like it every week.</h2>
      {newsletter_form(compact=True)}
    </aside>
  </div>
</article>
<section class="wrap section">
  <div class="section-head"><h2>Keep reading</h2></div>
  <div class="card-grid">{''.join(post_card(q) for q in related)}</div>
</section>"""
    write(f"{p['slug']}/index.html", layout(p["title"], body, description=p["description"],
          path=f"/{p['slug']}/", active=c["slug"], og_type="article",
          extra_head=f'<script type="application/ld+json">{json.dumps(ld)}</script>', image=p.get("image")))


def build_page(p):
    body = f"""
<section class="page-hero">
  <div class="wrap narrow"><h1>{esc(p['title'])}</h1>{f'<p class="lead">{esc(p["description"])}</p>' if p.get('description') else ''}</div>
</section>
<div class="wrap narrow post-body"><div class="prose">{p['html']}</div></div>"""
    write(f"{p['slug']}/index.html", layout(p["title"], body, description=p.get("description"),
          path=f"/{p['slug']}/", active=p["slug"]))


def build_search():
    index = [{"slug": p["slug"], "title": p["title"], "description": p["description"],
              "cat": CATS[p["category"]]["name"], "icon": p.get("icon") or CATS[p["category"]]["icon"],
              "minutes": p["minutes"],
              "text": re.sub(r"<[^>]+>", " ", p["html"])[:4000]} for p in posts]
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
  <div class="start-here">{''.join(f'<a class="chip" href="/{c["slug"]}/"><span>{c["icon"]}</span>{esc(c["name"])}</a>' for c in SITE['categories'])}</div>
  <p><a class="btn btn-accent" href="/search/">Search the site</a></p>
</div></section>"""
    write("404.html", layout("Page not found", body, path="/404.html"))


def build_feeds():
    base = SITE["url"].rstrip("/")
    urls = ["/"] + [f"/{s}/" for s in CATS] + [f"/{p['slug']}/" for p in pages] + [f"/{p['slug']}/" for p in posts]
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
    build_search()
    build_404()
    build_feeds()
    print(f"Built {len(posts)} articles, {len(pages)} pages -> {OUT}")


if __name__ == "__main__":
    main()
