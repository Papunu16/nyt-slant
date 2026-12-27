#!/usr/bin/env python3
"""
Build the SLANT static site.

Reads every edition in editions/YYYY-MM-DD.json and writes plain HTML/CSS to site/:

  site/index.html                  latest edition
  site/editions/index.html         archive list
  site/editions/YYYY-MM-DD.html    one page per edition
  site/styles.css                  copied from assets/styles.css
  site/feed.xml                    RSS feed of editions

Usage:
  python3 build.py            # build
  python3 build.py --check    # build, then validate output (links, anchors, required sections)

Edition JSON schema (editions/YYYY-MM-DD.json), dual-column format:
{
  "date": "YYYY-MM-DD",
  "edition_label": "Saturday, December 26, 2026",
  "edition_number": 1,
  "intro": "optional one-paragraph intro",
  "against_gop": [ story, ... ],        # left column: "Slant Against Trump / GOP"
  "toward_democrats": [ story, ... ]    # right column: "Slant Toward Democrats / Progressive Causes"
}

story:
{
  "headline": "Headline shown in the index and analysis (NYT headline for news stories)",
  "url": "https://www.nytimes.com/...",          # primary source
  "sources": [{"label": "...", "url": "https://www.nytimes.com/..."}],   # optional, defaults to url
  "topic": "optional topic label",
  "section": "Politics",
  "feeds": ["Homepage", "Politics"],
  "published": "December 26, 2026",
  "byline": "Reporter Name",
  "deck": "NYT summary line (optional)",
  "facts": "Neutral TL;DR",
  "slant": ["Paragraph 1", "Paragraph 2"]
}

Legacy format with a flat "stories" list is still supported (rendered as one list).
No JavaScript. Standard library only.
"""
import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDITIONS_DIR = ROOT / "editions"
ASSETS_DIR = ROOT / "assets"
OUT = ROOT / "site"

SITE_NAME = "SLANT"
SUBHEAD = "All the news fit to spin."
SITE_URL = "https://nyt-slant.netlify.app"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

SIDES = [
    ("against_gop", "against", "Slant Against Trump / GOP"),
    ("toward_democrats", "dems", "Slant Toward Democrats / Progressive Causes"),
]


def e(text):
    return html.escape(str(text), quote=True)


ALLOWED_HOSTS = (
    "https://www.nytimes.com/",
    "https://www.washingtonpost.com/",
    "https://www.latimes.com/",
    "https://www.politico.com/",
    "https://www.theatlantic.com/",
    "https://www.cnn.com/",
    "https://edition.cnn.com/",
    "https://www.ms.now/",
    "https://ms.now/",
    "https://www.msnbc.com/",
    "https://msnbc.com/",
)
OUTLETS = {
    "New York Times",
    "Washington Post",
    "Los Angeles Times",
    "Politico",
    "The Atlantic",
    "CNN",
    "MS NOW",
}


def validate_story(path, s, where):
    for key in ("headline", "url", "facts", "slant", "outlet"):
        if not s.get(key):
            raise SystemExit(f"{path.name}: {where} missing '{key}'")
    if s["outlet"] not in OUTLETS:
        raise SystemExit(f"{path.name}: {where} unknown outlet: {s['outlet']}")
    meter = s.get("slant_meter")
    if not isinstance(meter, int) or isinstance(meter, bool) or not 1 <= meter <= 10:
        raise SystemExit(f"{path.name}: {where} slant_meter must be an integer from 1 to 10")
    urls = [s["url"]] + [x.get("url", "") for x in s.get("sources") or []]
    for u in urls:
        if not any(str(u).startswith(h) for h in ALLOWED_HOSTS):
            raise SystemExit(f"{path.name}: {where} url is not from the seven-outlet source pool: {u}")
    if isinstance(s["slant"], str):
        s["slant"] = [s["slant"]]
    if not s.get("sources"):
        s["sources"] = [{"label": s["headline"], "url": s["url"]}]
    label = s.get("callout_label")
    text = s.get("callout_text") or s.get("big_slant")
    if not label or not text:
        raise SystemExit(f"{path.name}: {where} missing callout_label and callout_text")
    if label not in ("The Big Slant", "What They Left Out / Massaged"):
        raise SystemExit(f"{path.name}: {where} callout_label must be 'The Big Slant' or 'What They Left Out / Massaged'")
    s["callout_label"] = label
    s["callout_text"] = text


def load_editions():
    editions = []
    for path in sorted(EDITIONS_DIR.glob("*.json")):
        if not DATE_RE.match(path.stem):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("date") != path.stem:
            raise SystemExit(f"{path.name}: 'date' must match the filename")
        if data.get("against_gop") or data.get("toward_democrats"):
            data["_dual"] = True
            total = 0
            for key, _, _ in SIDES:
                group = data.get(key) or []
                for i, s in enumerate(group, 1):
                    validate_story(path, s, f"{key} story {i}")
                total += len(group)
            if not total:
                raise SystemExit(f"{path.name}: no stories")
            data["_count"] = total
        else:
            data["_dual"] = False
            stories = data.get("stories") or []
            if not stories:
                raise SystemExit(f"{path.name}: no stories")
            for i, s in enumerate(stories, 1):
                validate_story(path, s, f"story {i}")
            data["_count"] = len(stories)
        editions.append(data)
    if not editions:
        raise SystemExit("No editions found in editions/")
    editions.sort(key=lambda d: d["date"], reverse=True)
    return editions


def label_for(ed):
    if ed.get("edition_label"):
        return ed["edition_label"]
    d = datetime.strptime(ed["date"], "%Y-%m-%d")
    return d.strftime("%A, %B ") + str(d.day) + d.strftime(", %Y")


def page(title, body, css_href, home_href, archive_href, description):
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#0b0b0c">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:type" content="website">
<meta property="og:image" content="https://nyt-slant.netlify.app/slant-logo.png">
<link rel="stylesheet" href="{css_href}">
<link rel="alternate" type="application/rss+xml" title="{e(SITE_NAME)}" href="{home_href}feed.xml">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%230b0b0c'/%3E%3Ctext x='16' y='23' font-family='Georgia,serif' font-size='20' font-weight='bold' fill='%23dc2626' text-anchor='middle'%3ES%3C/text%3E%3C/svg%3E">
</head>
<body id="top">
<div class="topbar">
  <div class="wrap">
    <span>Daily media analysis <span class="dot">&#9632;</span> Independent commentary</span>
    <nav aria-label="Primary">
      <a href="{home_href}">Latest Edition</a>
      <a href="{home_href}#about">About</a>
      <a href="{archive_href}">Archive</a>
    </nav>
  </div>
</div>
{body}
<footer>
  <div class="wrap">
    <div>
      <div class="fname">{e(SITE_NAME)}</div>
      <p>{e(SUBHEAD)}</p>
    </div>
    <p>Independent commentary and criticism of news coverage. Not affiliated with The New York Times, The Washington Post, the Los Angeles Times, Politico, The Atlantic, CNN, or MS NOW. Headlines link to the original articles.</p>
  </div>
</footer>
</body>
</html>
"""


def masthead(ed, home_href):
    num = ed.get("edition_number")
    num_html = f'<span>Edition No. {int(num)}</span><span class="rule" aria-hidden="true"></span>' if num else ""
    return f"""<header class="masthead">
  <div class="wrap">
    <p class="kicker">A daily read of seven outlets: NYT, Washington Post, Los Angeles Times, Politico, The Atlantic, CNN and MS NOW</p>
    <h1 class="sr-only"><a href="{home_href}">{e(SITE_NAME)}</a></h1>
    <a class="logo-link" href="{home_href}"><img class="logo" src="{home_href}slant-logo.png" width="961" height="300" alt="SLANT"></a>
    <p class="subhead">{e(SUBHEAD)}</p>
    <div class="edition-line">
      {num_html}<strong>{e(label_for(ed))}</strong><span class="rule" aria-hidden="true"></span><span>{ed["_count"]} analyses</span>
    </div>
  </div>
</header>"""


def anchor(slug, i):
    return f"story-{slug}-{i}"



def meter_html(s, compact=False):
    n = int(s["slant_meter"])
    segs = "".join(f'<i class="{"on" if i <= n else ""}"></i>' for i in range(1, 11))
    cls = "meter compact" if compact else "meter"
    return (
        f'<span class="{cls}" role="img" aria-label="Slant Meter {n} out of 10">'
        f'<span class="meter-label">Slant Meter</span>'
        f'<span class="meter-bar" aria-hidden="true">{segs}</span>'
        f'<span class="meter-num">{n}/10</span></span>'
    )


def outlet_tag(s):
    return f'<span class="outlet">{e(s.get("outlet", ""))}</span>'

def index_html(ed):
    cols = []
    for key, slug, title in SIDES:
        group = ed.get(key) or []
        items = []
        for i, s in enumerate(group, 1):
            meta = " &middot; ".join(x for x in [e(s.get("outlet", "")), e(s.get("published", ""))] if x)
            items.append(
                f'<li><a href="#{anchor(slug, i)}"><span class="idx-num">{i:02d}</span>'
                f'<span class="idx-text"><span class="idx-headline">{e(s["headline"])}</span>'
                f'<span class="idx-meta">{meta}</span>{meter_html(s, compact=True)}</span></a></li>'
            )
        cols.append(f"""    <div class="index-col side-{slug}">
      <div class="index-col-head">
        <h3>{e(title)}</h3>
        <span class="index-count">{len(group)} stories</span>
      </div>
      <ol class="index-list">
{chr(10).join(items)}
      </ol>
    </div>""")
    intro = f'<p class="index-intro">{e(ed["intro"])}</p>' if ed.get("intro") else ""
    return f"""<section class="today" id="todays-edition" aria-labelledby="today-title">
  <div class="today-head">
    <h2 id="today-title">In Today&rsquo;s Edition</h2>
    <span class="today-rule" aria-hidden="true"></span>
  </div>
  {intro}
  <div class="index-grid">
{chr(10).join(cols)}
  </div>
</section>"""


def sources_html(s):
    srcs = s.get("sources") or []
    if len(srcs) == 1:
        u = srcs[0]["url"]
        outlet = s.get("outlet") or "the original"
        return f'<a class="source-link" href="{e(u)}" target="_blank" rel="noopener noreferrer">Read the original at {e(outlet)} &rarr;</a>'
    items = "\n".join(
        f'        <li><a href="{e(x["url"])}" target="_blank" rel="noopener noreferrer">{e(x["label"])}</a></li>' for x in srcs
    )
    return f"""<div class="sources">
        <span class="sources-label">Sources</span>
        <ul>
{items}
        </ul>
      </div>"""


def story_image_html(s, prefix):
    src = s.get("image")
    if not src:
        return ""
    alt = s.get("image_alt") or s.get("headline") or ""
    return (
        f'<figure class="story-art">'
        f'<img src="{e(prefix + src)}" alt="{e(alt)}" width="640" height="360" loading="lazy">'
        f'</figure>'
    )


def story_html(slug, side_title, i, s, show_nyt_headline, prefix=""):
    feeds = s.get("feeds") or []
    sec_text = " &middot; ".join(e(f) for f in feeds) if feeds else e(s.get("section", ""))
    byline = f'<span class="byline">By {e(s["byline"])}</span>' if s.get("byline") else ""
    topic = f'<p class="topic">Topic: {e(s["topic"])}</p>' if s.get("topic") else ""
    deck = ""
    if s.get("deck"):
        deck = f'<p class="deck"><span class="deck-label">NYT summary</span>{e(s["deck"])}</p>'
    heading = (
        f'<p class="outlet-line">{outlet_tag(s)}</p>'
        f'<h3 class="story-title"><a href="{e(s["url"])}" target="_blank" rel="noopener noreferrer">{e(s["headline"])}</a></h3>'
    )
    slant = "\n".join(f"        <p>{e(p)}</p>" for p in s["slant"])
    return f"""    <article class="story side-{slug}" id="{anchor(slug, i)}">
      <div class="story-meta">
        <span class="story-num">{i:02d}</span>
        <span class="sec">{sec_text}</span>
        <span class="date">{e(s.get("published", ""))}</span>
        {byline}
      </div>
      <div class="story-body">
        <p class="badge">{e(side_title)}</p>
        {meter_html(s)}
        {topic}
        {heading}
        {story_image_html(s, prefix)}
        {deck}
        {sources_html(s)}
        <div class="block facts">
          <h4>The Facts</h4>
          <p>{e(s["facts"])}</p>
        </div>
        <div class="block slant">
          <h4>The Slant</h4>
{slant}
          <aside class="callout">
            <p class="callout-label">{e(s["callout_label"])}</p>
            <p class="callout-text">{e(s["callout_text"])}</p>
          </aside>
        </div>
        <p class="back-link"><a href="#todays-edition">&uarr; Back to In Today&rsquo;s Edition</a></p>
      </div>
    </article>"""


def analyses_html(ed, prefix=""):
    parts = []
    for key, slug, title in SIDES:
        group = ed.get(key) or []
        if not group:
            continue
        show_nyt = slug == "against"
        stories = "\n".join(story_html(slug, title, i, s, show_nyt, prefix) for i, s in enumerate(group, 1))
        parts.append(f"""  <section class="side-group side-{slug}" id="group-{slug}" aria-label="{e(title)}">
    <div class="side-head">
      <h2>{e(title)}</h2>
      <span class="side-count">{len(group)} analyses</span>
    </div>
{stories}
  </section>""")
    return "\n".join(parts)


def legacy_html(ed, prefix=""):
    stories = "\n".join(story_html("against", "Slant Against Trump / GOP", i, s, True, prefix) for i, s in enumerate(ed["stories"], 1))
    return f'<section class="side-group side-against">\n{stories}\n</section>'


ABOUT = """<section class="about" id="about">
  <p class="section-label">About / How It Works</p>
  <div>
    <h2>The facts first. Then the framing.</h2>
    <p>SLANT reads the political coverage in The New York Times, The Washington Post, the Los Angeles Times, Politico, The Atlantic, CNN and MS NOW. Seven outlets. Two directions. We separate what happened from how it was told.</p>
    <ol class="steps">
      <li><span class="n">01</span><h3>The daily pull</h3><p>We pull top political stories from The New York Times, The Washington Post, the Los Angeles Times, Politico, The Atlantic, CNN and MS NOW, news and opinion, and look at how each outlet treats both parties.</p></li>
      <li><span class="n">02</span><h3>The Facts</h3><p>Two or three sentences. What actually happened. No adjectives doing the arguing.</p></li>
      <li><span class="n">03</span><h3>The Slant</h3><p>Four to six sentences. Loaded words, headline framing, omissions, selective sourcing. Quoted from the piece. Each one ends with a call-out: The Big Slant, or What They Left Out / Massaged.</p></li>
    </ol>
    <div class="two-sides">
      <div class="side-against"><h3>Slant Against Trump / GOP</h3><p>Coverage that frames President Trump, his administration or the Republican Party through loaded language, hostile framing, missing context or one-sided sourcing.</p></div>
      <div class="side-dems"><h3>Slant Toward Democrats / Progressive Causes</h3><p>Coverage that treats Democrats or progressive causes more favorably, softens scrutiny of them, or frames their critics and rivals more harshly.</p></div>
    </div>
    <div class="lookfor">
      <h3>The Slant Meter</h3>
      <dl>
        <dt>1 to 10</dt><dd>Every story gets a Slant Meter. 1 is a light lean. 10 is the most slanted. The bar fills to match the number.</dd>
        <dt>Loaded language</dt><dd>Words that pass judgment while posing as description.</dd>
        <dt>Framing</dt><dd>Which angle leads, what the headline asserts, and whose version sets the terms.</dd>
        <dt>Omissions</dt><dd>Facts, context or responses a reader needs and doesn&rsquo;t get, or gets too late.</dd>
      </dl>
    </div>
    <p style="margin-top:22px">The meter is our judgment, not a scientific score. Every call is tied to the article&rsquo;s own headline, summary or text.</p>
  </div>
</section>"""

def archive_list(editions, prefix):
    items = []
    for ed in editions:
        href = f"{prefix}editions/{ed['date']}.html"
        mark = " (latest)" if ed is editions[0] else ""
        items.append(
            f'<li><a href="{href}">{e(label_for(ed))}{mark}</a>'
            f'<span class="count">{ed["_count"]} analyses</span></li>'
        )
    return "\n".join(items)


def edition_page(ed, editions, is_home):
    prefix = "" if is_home else "../"
    if ed["_dual"]:
        top = index_html(ed)
        body_stories = analyses_html(ed, prefix)
    else:
        top = ""
        body_stories = legacy_html(ed, prefix)
    body = f"""{masthead(ed, prefix or "./")}
<div class="explainer">
  <div class="wrap">
    <p>How the left-wing mainstream media slants the truth. Daily. Here is your daily dose of bias.</p>
  </div>
</div>
<main class="wrap">
{top}
<div class="analyses">
{body_stories}
</div>
{ABOUT}
<section class="archive" id="archive">
  <p class="section-label">Archive</p>
  <ul>
{archive_list(editions, prefix)}
  </ul>
</section>
</main>"""
    title = f"{SITE_NAME} — {label_for(ed)}" if not is_home else f"{SITE_NAME} — {SUBHEAD}"
    desc = f"{SITE_NAME}. {SUBHEAD} Daily analysis of framing, loaded language, omissions and selective sourcing in political coverage from The New York Times, The Washington Post, the Los Angeles Times, Politico, The Atlantic, CNN and MS NOW."
    return page(title, body, f"{prefix}styles.css", prefix or "./", f"{prefix}editions/index.html", desc)


def archive_index(editions):
    body = f"""<header class="masthead">
  <div class="wrap">
    <p class="kicker">A daily read of seven outlets: NYT, Washington Post, Los Angeles Times, Politico, The Atlantic, CNN and MS NOW</p>
    <h1 class="sr-only"><a href="../">{e(SITE_NAME)}</a></h1>
    <a class="logo-link" href="../"><img class="logo" src="../slant-logo.png" width="961" height="300" alt="SLANT"></a>
    <p class="subhead">{e(SUBHEAD)}</p>
    <div class="edition-line"><strong>Archive</strong><span class="rule" aria-hidden="true"></span><span>{len(editions)} edition{"s" if len(editions) != 1 else ""}</span></div>
  </div>
</header>
<main class="wrap">
<section class="archive" style="border-top:0">
  <p class="section-label">All editions</p>
  <ul>
{archive_list(editions, "../")}
  </ul>
</section>
</main>"""
    return page(f"Archive — {SITE_NAME}", body, "../styles.css", "../", "index.html", f"All editions of {SITE_NAME}.")


def all_stories(ed):
    if ed["_dual"]:
        out = []
        for key, _, _ in SIDES:
            out.extend(ed.get(key) or [])
        return out
    return ed["stories"]


def rss(editions):
    items = []
    for ed in editions:
        d = datetime.strptime(ed["date"], "%Y-%m-%d").replace(hour=12, tzinfo=timezone.utc)
        link = f"{SITE_URL}/editions/{ed['date']}.html"
        heads = "; ".join(s["headline"] for s in all_stories(ed))
        items.append(f"""    <item>
      <title>{e(SITE_NAME)} — {e(label_for(ed))}</title>
      <link>{link}</link>
      <guid isPermaLink="true">{link}</guid>
      <pubDate>{format_datetime(d)}</pubDate>
      <description>{e(heads)}</description>
    </item>""")
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>{e(SITE_NAME)}</title>
    <link>{SITE_URL}/</link>
    <description>{e(SUBHEAD)}</description>
    <language>en-us</language>
{chr(10).join(items)}
  </channel>
</rss>
"""


def build():
    editions = load_editions()
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "editions").mkdir(parents=True)
    shutil.copyfile(ASSETS_DIR / "styles.css", OUT / "styles.css")
    logo = ASSETS_DIR / "slant-logo.png"
    logo_b64 = ASSETS_DIR / "slant-logo.png.b64"
    if not logo.exists() and logo_b64.exists():
        import base64
        logo.write_bytes(base64.b64decode(logo_b64.read_text()))
    if not logo.exists():
        raise SystemExit("assets/slant-logo.png is missing")
    shutil.copyfile(logo, OUT / "slant-logo.png")
    stories_src = ASSETS_DIR / "stories"
    if stories_src.exists():
        shutil.copytree(stories_src, OUT / "stories")
    (OUT / "index.html").write_text(edition_page(editions[0], editions, True), encoding="utf-8")
    for ed in editions:
        (OUT / "editions" / f"{ed['date']}.html").write_text(edition_page(ed, editions, False), encoding="utf-8")
    (OUT / "editions" / "index.html").write_text(archive_index(editions), encoding="utf-8")
    (OUT / "feed.xml").write_text(rss(editions), encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    print(f"Built {len(editions)} edition(s). Latest: {editions[0]['date']} ({editions[0]['_count']} analyses)")
    return editions


def check(editions):
    errors = []
    index = (OUT / "index.html").read_text(encoding="utf-8")
    latest = editions[0]
    needles = [SITE_NAME, SUBHEAD, 'id="about"', "About / How It Works", "The Facts", "The Slant", "Slant Meter", "Washington Post", "Los Angeles Times"]
    if "The New York Times Slant" in index or "The Biased Post-Times" in index:
        errors.append("index.html still uses an old site name")
    if "How the left-wing mainstream media slants the truth. Daily. Here is your daily dose of bias." not in index:
        errors.append("index.html missing explainer banner")
    if 'src="slant-logo.png"' not in index and 'src="./slant-logo.png"' not in index:
        errors.append("index.html missing logo image")
    if 'alt="SLANT"' not in index:
        errors.append("index.html logo missing alt SLANT")
    if 'og:image' not in index:
        errors.append("index.html missing og:image")
    logo_out = OUT / "slant-logo.png"
    if not logo_out.exists() or logo_out.stat().st_size < 1000:
        errors.append("site/slant-logo.png missing or empty")
    if latest["_dual"]:
        needles += ["In Today&rsquo;s Edition", "Slant Against Trump / GOP", "Slant Toward Democrats / Progressive Causes"]
    for needle in needles:
        if needle not in index:
            errors.append(f"index.html missing: {needle}")
    if "<script" in index.lower():
        errors.append("index.html contains a script tag")
    ids = set(re.findall(r'id="([^"]+)"', index))
    if latest["_dual"]:
        for key, slug, _ in SIDES:
            group = latest.get(key) or []
            for i, s in enumerate(group, 1):
                a = anchor(slug, i)
                if f'href="#{a}"' not in index:
                    errors.append(f"index missing link to #{a}")
                if a not in ids:
                    errors.append(f"missing analysis anchor {a}")
    for s in all_stories(latest):
        if e(s["headline"]) not in index:
            errors.append(f"index.html missing headline: {s['headline']}")
        for src in s["sources"]:
            if e(src["url"]) not in index:
                errors.append(f"index.html missing url: {src['url']}")

    if latest["_dual"]:
        for key, _, _ in SIDES:
            if len(latest.get(key) or []) != 5:
                errors.append(f"{key} should have 5 stories")
    meters = index.count('class="meter')
    if meters < latest["_count"] * 2:
        errors.append(f"expected slant meters in index and stories, found {meters}")
    for s in all_stories(latest):
        n = s.get("slant_meter")
        if f'{n}/10' not in index:
            errors.append(f"missing meter value {n}/10 for {s['headline']}")
        if e(s.get("outlet", "")) not in index:
            errors.append(f"missing outlet tag for {s['headline']}")
        if e(s.get("callout_label", "")) not in index or e(s.get("callout_text", "")) not in index:
            errors.append(f"missing call-out for {s['headline']}")
    if index.count('class="callout"') != latest["_count"]:
        errors.append("call-out box count does not match story count")
    n_articles = index.count('<article class="story')
    if n_articles != latest["_count"]:
        errors.append(f"story count mismatch: {n_articles} vs {latest['_count']}")
    for f in OUT.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        page_ids = set(re.findall(r'id="([^"]+)"', text))
        for href in re.findall(r'href="([^"]+)"', text):
            if href.startswith(("http://", "https://", "data:", "mailto:")):
                continue
            if href.startswith("#"):
                if href[1:] not in page_ids:
                    errors.append(f"{f.relative_to(OUT)}: broken anchor {href}")
                continue
            path_part, _, frag = href.partition("#")
            if path_part in ("./", "../"):
                target = (f.parent / path_part / "index.html").resolve()
            else:
                target = (f.parent / path_part).resolve()
                if path_part.endswith("/"):
                    target = target / "index.html"
            if not target.exists():
                errors.append(f"{f.relative_to(OUT)}: broken local link {href}")
            elif frag and f'id="{frag}"' not in target.read_text(encoding="utf-8"):
                errors.append(f"{f.relative_to(OUT)}: broken anchor {href}")
    if errors:
        print("CHECK FAILED")
        for err in errors:
            print(" -", err)
        sys.exit(1)
    print("Check passed.")


if __name__ == "__main__":
    eds = build()
    if "--check" in sys.argv:
        check(eds)
