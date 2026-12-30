#!/usr/bin/env python3
import html
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

PUBLICATION = "https://thedreammachine.substack.com"
PUBLICATION_HOSTS = ("thedreammachine.substack.com", "jackie.substack.com")
SITE = "https://jackieluo.com"
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "writing"
ELSEWHERE = Path(__file__).resolve().parent / "elsewhere.json"


def fetch_json(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def fetch_posts():
    posts = []
    offset = 0
    while True:
        query = f"&offset={offset}" if offset else ""
        page = fetch_json(f"{PUBLICATION}/api/v1/posts?limit=50{query}")["posts"]
        posts += page
        if len(page) < 50:
            break
        offset += 50
    return [
        p for p in posts
        if p.get("is_published", True) and p["audience"] == "everyone" and p.get("body_html")
    ]


def attrs_of(tag):
    match = re.search(r'data-attrs="([^"]*)"', tag)
    return json.loads(html.unescape(match.group(1))) if match else {}


def esc(text):
    return html.escape(text or "", quote=True)


def convert_image(match):
    block = match.group(0)
    img = re.search(r"<img [^>]*>", block).group(0)
    meta = attrs_of(img)
    src = html.unescape(re.search(r' src="([^"]*)"', img).group(1))
    srcset = re.search(r' srcset="([^"]*)"', img)
    width, height = meta.get("width"), meta.get("height")
    caption = re.search(r"<figcaption[^>]*>(.*?)</figcaption>", block, re.S)
    dims = f' width="{width}" height="{height}"' if width and height else ""
    sizes = f' srcset="{srcset.group(1)}" sizes="(max-width: 720px) 100vw, 680px"' if srcset else ""
    alt = esc(meta.get("alt") or "")
    wide = " wide" if "sizing-large" in img or "sizing-fullscreen" in img else ""
    out = (
        f'<figure class="image{wide}"><img src="{esc(src)}"{sizes}{dims} alt="{alt}" loading="lazy" decoding="async">'
    )
    if caption and caption.group(1).strip():
        out += f"<figcaption>{caption.group(1).strip()}</figcaption>"
    return out + "</figure>"


def convert_spotify(match):
    meta = attrs_of(match.group(0))
    title, subtitle, url = meta.get("title"), meta.get("subtitle"), meta.get("url")
    if not url:
        return ""
    label = esc(title)
    if subtitle:
        label += f' <span class="by">{esc(subtitle)}</span>'
    return f'<p class="listen"><a href="{esc(url)}" target="_blank"><span class="note" aria-hidden="true">♪</span> {label}</a></p>'


def convert_tweet(match):
    meta = attrs_of(match.group(0))
    text = esc(meta.get("full_text")).replace("\n", "<br>")
    name, user = esc(meta.get("name")), esc(meta.get("username"))
    url = esc(meta.get("url", "").split("?")[0])
    return (
        f'<blockquote class="post"><p>{text}</p>'
        f'<cite><a href="{url}" target="_blank">{name} (@{user})</a></cite></blockquote>'
    )


def convert_instagram(match):
    meta = attrs_of(match.group(0))
    url = f"https://www.instagram.com/p/{meta.get('instagram_id')}/"
    thumb = meta.get("thumbnail_url")
    caption = esc(meta.get("title") or meta.get("author_name") or "instagram")
    if not thumb:
        return f'<p class="listen"><a href="{url}" target="_blank">{caption}</a></p>'
    return (
        f'<figure class="image"><a href="{url}" target="_blank"><img src="{esc(thumb)}" alt="" loading="lazy"></a>'
        f"<figcaption>{caption}</figcaption></figure>"
    )


def convert_digest(match, slugs):
    meta = attrs_of(match.group(0))
    link = local_link(meta.get("canonical_url", ""), slugs)
    return (
        f'<p class="related"><a href="{esc(link)}">{esc(meta.get("title"))}</a>'
        f'<span>{esc(meta.get("caption"))}</span></p>'
    )


def local_link(url, slugs):
    match = re.match(r"https?://(?:open\.substack\.com/pub/thedreammachine|(?:%s))/p/([\w-]+)" % "|".join(
        re.escape(h) for h in PUBLICATION_HOSTS), url)
    if match and match.group(1) in slugs:
        return f"/writing/{match.group(1)}/"
    return url


def rewrite_links(body, slugs):
    def anchor(match):
        url = html.unescape(match.group(1))
        local = local_link(url, slugs)
        if local != url:
            return f'<a href="{local}">'
        if re.match(r"https?://(%s)/?(subscribe.*)?$" % "|".join(re.escape(h) for h in PUBLICATION_HOSTS), url):
            return '<a href="#subscribe">'
        return f'<a href="{esc(url)}" target="_blank">'
    return re.sub(r'<a href="([^"]*)"[^>]*>', anchor, body)


def convert_body(body, slugs):
    body = re.sub(r'<div class="captioned-image-container">.*?</figure></div>', convert_image, body, flags=re.S)
    body = re.sub(r'<iframe class="spotify-wrap"[^>]*></iframe>', convert_spotify, body)
    body = re.sub(r'<div class="twitter-embed"[^>]*></div>', convert_tweet, body)
    body = re.sub(r'<div class="instagram-embed-wrap"[^>]*></div>', convert_instagram, body)
    body = re.sub(r'<div class="digest-post-embed"[^>]*></div>', lambda m: convert_digest(m, slugs), body)
    body = re.sub(r'<p class="button-wrapper"[^>]*>.*?</p>', "", body, flags=re.S)
    body = re.sub(r"<div><hr></div>", "<hr>", body)
    body = re.sub(r"<p>(\s|&nbsp;)*</p>", "", body)
    body = re.sub(r"&nbsp;", " ", body)
    return rewrite_links(body, slugs)


def long_date(iso):
    d = datetime.fromisoformat(iso[:10])
    return f"{d.strftime('%B').lower()} {d.day}, {d.year}"


def short_date(iso):
    d = datetime.fromisoformat(iso[:10])
    return f"{d.strftime('%b').lower()} {d.day}"


HEAD = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title}</title>
    <meta name="description" content="{description}" />
    <link rel="canonical" href="{canonical}" />
    <meta property="og:type" content="{og_type}" />
    <meta property="og:title" content="{og_title}" />
    <meta property="og:description" content="{description}" />
    <meta property="og:url" content="{canonical}" />
{og_image}    <meta name="twitter:card" content="{card}" />
    <link rel="icon" type="image/svg+xml" href="/static/img/favicon.svg" />
    <link rel="alternate" type="application/rss+xml" title="the dream machine" href="{publication}/feed" />
    <link rel="stylesheet" href="https://use.typekit.net/oud1bnu.css" />
    <link rel="stylesheet" type="text/css" href="/static/css/writing.css" />
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-NSXDZRC303"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag() {{
        dataLayer.push(arguments);
      }}
      gtag("js", new Date());
      gtag("config", "G-NSXDZRC303");
    </script>
  </head>
"""

SUBSCRIBE = """    <section class="subscribe" id="subscribe">
      <p class="pitch">
        <a href="{publication}" target="_blank">the dream machine</a> is where i write about our minds, machines, and
        mythologies. get new essays by email.
      </p>
      <form action="{publication}/subscribe" method="get" target="_blank">
        <label class="visually-hidden" for="subscribe-email">email address</label>
        <input id="subscribe-email" type="email" name="email" placeholder="your email" autocomplete="email" required />
        <button type="submit">subscribe</button>
      </form>
    </section>
"""


def head(**fields):
    image = fields.pop("image", None)
    og_image = f'    <meta property="og:image" content="{esc(image)}" />\n' if image else ""
    return HEAD.format(
        og_image=og_image,
        card="summary_large_image" if image else "summary",
        publication=PUBLICATION,
        **fields,
    )


def nav():
    return """    <nav class="crumbs">
      <a href="/">jackie luo</a><span aria-hidden="true">/</span><a href="/writing/">writing</a>
    </nav>
"""


def responses(post):
    url = esc(post["canonical_url"])
    likes = post.get("reaction_count") or 0
    comments = post.get("comment_count") or 0
    comment_label = f"{comments} comment{'s' if comments != 1 else ''}" if comments else "leave a comment"
    return (
        '      <footer class="responses">\n'
        f'        <a href="{url}" target="_blank"><svg class="glyph" aria-hidden="true" viewBox="0 0 24 24"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/></svg>'
        f'{likes if likes else "like"}<span class="visually-hidden"> likes on substack</span></a>\n'
        f'        <a href="{url}/comments" target="_blank"><svg class="glyph" aria-hidden="true" viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/></svg>{comment_label}</a>\n'
        "      </footer>\n"
    )


def render_post(post, newer, older, slugs):
    title = post["title"]
    subtitle = post.get("subtitle") or ""
    body = convert_body(post["body_html"], slugs)
    neighbors = ""
    if newer or older:
        neighbors = '    <nav class="neighbors">\n'
        neighbors += (
            f'      <a class="older" href="/writing/{older["slug"]}/"><span>older</span>{esc(older["title"])}</a>\n'
            if older else "      <span></span>\n"
        )
        neighbors += (
            f'      <a class="newer" href="/writing/{newer["slug"]}/"><span>newer</span>{esc(newer["title"])}</a>\n'
            if newer else "      <span></span>\n"
        )
        neighbors += "    </nav>\n"
    return (
        head(
            title=f"{esc(title)} / jackie luo",
            og_title=esc(title),
            description=esc(subtitle or post.get("description") or ""),
            canonical=f"{SITE}/writing/{post['slug']}/",
            og_type="article",
            image=post.get("cover_image"),
        )
        + '  <body class="piece">\n'
        + nav()
        + "    <article>\n"
        + "      <header>\n"
        + f"        <h1>{esc(title)}</h1>\n"
        + (f'        <p class="subtitle">{esc(subtitle)}</p>\n' if subtitle else "")
        + f'        <p class="meta"><time datetime="{post["post_date"][:10]}">{long_date(post["post_date"])}</time>'
        + f'<span aria-hidden="true">·</span><a href="{esc(post["canonical_url"])}" target="_blank">the dream machine</a></p>\n'
        + "      </header>\n"
        + f'      <div class="body">\n{body}\n      </div>\n'
        + responses(post)
        + "    </article>\n"
        + SUBSCRIBE.format(publication=PUBLICATION)
        + neighbors
        + "  </body>\n</html>\n"
    )


def render_index(posts, elsewhere):
    entries = [
        {
            "date": p["post_date"][:10],
            "title": p["title"],
            "subtitle": p.get("subtitle") or "",
            "href": f"/writing/{p['slug']}/",
            "venue": None,
        }
        for p in posts
    ] + [
        {"date": e["date"], "title": e["title"], "subtitle": "", "href": e["url"], "venue": e["venue"]}
        for e in elsewhere
    ]
    entries.sort(key=lambda e: e["date"], reverse=True)
    rows = []
    year = None
    for e in entries:
        if e["date"][:4] != year:
            if year:
                rows.append("        </ol>\n      </section>")
            year = e["date"][:4]
            rows.append(f'      <section class="year">\n        <h2>{year}</h2>\n        <ol>')
        target = ' target="_blank"' if e["venue"] else ""
        venue = f'<span class="venue">{esc(e["venue"])} ↗</span>' if e["venue"] else ""
        subtitle = f'<span class="sub">{esc(e["subtitle"])}</span>' if e["subtitle"] else ""
        rows.append(
            f'          <li><a href="{esc(e["href"])}"{target}><time datetime="{e["date"]}">{short_date(e["date"])}</time>'
            f'<span class="name">{esc(e["title"])}{venue}</span>{subtitle}</a></li>'
        )
    rows.append("        </ol>\n      </section>")
    return (
        head(
            title="writing / jackie luo",
            og_title="writing",
            description="essays on our minds, machines, and mythologies by jackie luo",
            canonical=f"{SITE}/writing/",
            og_type="website",
        )
        + '  <body class="archive">\n'
        + nav()
        + "    <main>\n"
        + "\n".join(rows)
        + "\n    </main>\n"
        + SUBSCRIBE.format(publication=PUBLICATION)
        + "  </body>\n</html>\n"
    )


def main():
    posts = sorted(fetch_posts(), key=lambda p: p["post_date"], reverse=True)
    elsewhere = json.loads(ELSEWHERE.read_text())
    slugs = {p["slug"] for p in posts}
    OUT.mkdir(exist_ok=True)
    for i, post in enumerate(posts):
        newer = posts[i - 1] if i > 0 else None
        older = posts[i + 1] if i + 1 < len(posts) else None
        page = OUT / post["slug"] / "index.html"
        page.parent.mkdir(exist_ok=True)
        page.write_text(render_post(post, newer, older, slugs))
    (OUT / "index.html").write_text(render_index(posts, elsewhere))
    print(f"wrote {len(posts)} pieces and the index to {OUT.relative_to(ROOT)}/", file=sys.stderr)


if __name__ == "__main__":
    main()
