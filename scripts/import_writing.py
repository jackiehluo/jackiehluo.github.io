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
ELSEWHERE_URLS = {e["url"]: e["slug"] for e in json.loads(ELSEWHERE.read_text())}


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


TRACKS = {}

PLAY = '<svg class="icon play-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.5v13l10.5-6.5z"/></svg><svg class="icon pause-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>'


def spotify_track(track_id):
    if track_id not in TRACKS:
        request = urllib.request.Request(f"https://open.spotify.com/embed/track/{track_id}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            page = response.read().decode()
        data = json.loads(re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', page, re.S).group(1))
        entity = data["props"]["pageProps"]["state"]["data"]["entity"]
        images = sorted(entity.get("visualIdentity", {}).get("image", []), key=lambda i: i.get("maxWidth", 0))
        art = next((i["url"] for i in images if i.get("maxWidth", 0) >= 300), images[-1]["url"] if images else None)
        TRACKS[track_id] = {
            "title": entity.get("name") or entity.get("title"),
            "artists": ", ".join(a["name"] for a in entity.get("artists", [])),
            "image": art,
            "preview": (entity.get("audioPreview") or {}).get("url"),
        }
    return TRACKS[track_id]


def convert_spotify(match):
    tag = match.group(0)
    meta = attrs_of(tag)
    found = re.search(r"/track/(\w+)", meta.get("url") or "") or re.search(r"/track/(\w+)", tag)
    if not found:
        return ""
    track_id = found.group(1)
    track = spotify_track(track_id)
    title = meta.get("title") or track["title"]
    artists = meta.get("subtitle") or track["artists"]
    image = track["image"] or meta.get("image")
    url = f"https://open.spotify.com/track/{track_id}"
    preview = f' data-preview="{esc(track["preview"])}"' if track["preview"] else ""
    return (
        f'<figure class="track" data-track="{track_id}"{preview}>'
        f'<img class="art" src="{esc(image)}" alt="" loading="lazy">'
        f'<span class="info"><span class="title">{esc(title)}</span><span class="by">{esc(artists)}</span></span>'
        f'<button class="play" type="button" aria-label="play {esc(title)}">{PLAY}</button>'
        f'<a class="open" href="{url}" target="_blank" aria-label="open {esc(title)} in spotify">spotify ↗</a>'
        '</figure>'
    )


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
    hosted = ELSEWHERE_URLS.get(url.split("?")[0])
    if hosted:
        return f"/writing/{hosted}/"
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


HEART = '<svg class="glyph" aria-hidden="true" viewBox="0 0 24 24"><path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/></svg>'
BUBBLE = '<svg class="glyph" aria-hidden="true" viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/></svg>'


def responses(piece):
    if piece["venue"] is not None:
        return ""
    url = esc(piece["url"])
    return (
        '      <footer class="responses">\n'
        f'        <a href="{url}" target="_blank">{HEART}like</a>\n'
        f'        <a href="{url}/comments" target="_blank">{BUBBLE}comment</a>\n'
        "      </footer>\n"
    )


def meta_line(piece):
    date = f'<time datetime="{piece["date"]}">{long_date(piece["date"])}</time>'
    if piece["venue"] is None:
        return f'        <p class="meta">{date}</p>\n'
    return (
        f'        <p class="meta">{date}<span aria-hidden="true">·</span>'
        f'originally in <a href="{esc(piece["url"])}" target="_blank">{esc(piece["venue"])} ↗</a></p>\n'
    )


def render_post(piece, newer, older):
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
            title=f"{esc(piece['title'])} / jackie luo",
            og_title=esc(piece["title"]),
            description=esc(piece["subtitle"]),
            canonical=f"{SITE}/writing/{piece['slug']}/",
            og_type="article",
            image=piece.get("image"),
        )
        + '  <body class="piece">\n'
        + nav()
        + "    <article>\n"
        + "      <header>\n"
        + f"        <h1>{esc(piece['title'])}</h1>\n"
        + (f'        <p class="subtitle">{esc(piece["subtitle"])}</p>\n' if piece["subtitle"] else "")
        + meta_line(piece)
        + "      </header>\n"
        + f'      <div class="body">\n{piece["body"]}\n      </div>\n'
        + responses(piece)
        + "    </article>\n"
        + SUBSCRIBE.format(publication=PUBLICATION)
        + neighbors
        + '    <script src="/static/js/track.js" defer></script>\n'
        + "  </body>\n</html>\n"
    )


def render_index(pieces):
    rows = []
    year = None
    for p in pieces:
        if p["date"][:4] != year:
            if year:
                rows.append("        </ol>\n      </section>")
            year = p["date"][:4]
            rows.append(f'      <section class="year">\n        <h2>{year}</h2>\n        <ol>')
        venue = f'<span class="venue">{esc(p["venue"])}</span>' if p["venue"] else ""
        subtitle = f'<span class="sub">{esc(p["subtitle"])}</span>' if p["subtitle"] else ""
        rows.append(
            f'          <li><a href="/writing/{p["slug"]}/"><time datetime="{p["date"]}">{short_date(p["date"])}</time>'
            f'<span class="name">{esc(p["title"])}{venue}</span>{subtitle}</a></li>'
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


def substack_pieces():
    posts = fetch_posts()
    slugs = {p["slug"] for p in posts}
    return [
        {
            "slug": p["slug"],
            "title": p["title"],
            "subtitle": p.get("subtitle") or p.get("description") or "",
            "date": p["post_date"][:10],
            "body": convert_body(p["body_html"], slugs),
            "url": p["canonical_url"],
            "venue": None,
            "image": p.get("cover_image"),
        }
        for p in posts
    ]


def elsewhere_pieces():
    pieces = []
    for e in json.loads(ELSEWHERE.read_text()):
        body = (ELSEWHERE.parent / "elsewhere" / f"{e['slug']}.html").read_text().strip()
        image = re.search(r'<img src="([^"]*)"', body)
        pieces.append({**e, "body": rewrite_links(body, set()), "image": image.group(1) if image else None})
    return pieces


def main():
    pieces = sorted(substack_pieces() + elsewhere_pieces(), key=lambda p: p["date"], reverse=True)
    OUT.mkdir(exist_ok=True)
    for i, piece in enumerate(pieces):
        newer = pieces[i - 1] if i > 0 else None
        older = pieces[i + 1] if i + 1 < len(pieces) else None
        page = OUT / piece["slug"] / "index.html"
        page.parent.mkdir(exist_ok=True)
        page.write_text(render_post(piece, newer, older))
    (OUT / "index.html").write_text(render_index(pieces))
    print(f"wrote {len(pieces)} pieces and the index to {OUT.relative_to(ROOT)}/", file=sys.stderr)


if __name__ == "__main__":
    main()
