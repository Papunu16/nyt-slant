#!/usr/bin/env python3
"""
Build The New York Times Slant static site.

Reads every edition in editions/YYYY-MM-DD.json and writes plain HTML/CSS to site/:

  site/index.html                  latest edition
  site/editions/index.html         archive list
  site/editions/YYYY-MM-DD.html    one page per edition
  site/styles.css                  copied from assets/styles.css
  site/feed.xml                    RSS feed of editions

Usage:
  python3 build.py            # build
  python3 build.py --check    # build, then validate output (links, required sections)

Edition JSON schema (editions/YYYY-MM-DD.json):
{
  "date": "YYYY-MM-DD",
  "edition_label": "Saturday, December 26, 2026",
  "edition_number": 1,
  "intro": "optional one-paragraph intro",
  "stories": [
    {
      "headline": "Exact NYT headline",
      "url": "https://www.nytimes.com/...",
      "section": "Politics",
      "feeds": ["Homepage", "Politics"],
      "published": "December 26, 2026",
      "byline": "Reporter Name",
      "deck": "NYT summary line (optional)",
      "facts": "Neutral TL;DR",
      "slant": ["Paragraph 1", "Paragraph 2"]
    }
  ]
}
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

SITE_NAME = "The New York Times Slant"
SUBHEAD = "All the news fit to spin."
SITE_URL = "https://nyt-slant.netlify.app"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def e(text):
    return html.escape(str(text), quote=True)


def load_editions():
    editions = []
    for path in sorted(EDITIONS_DIR.glob("*.json")):
        if not DATE_RE.match(path.stem):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("date") != path.stem:
            raise SystemExit(f"{path.name}: 'date' must match the filename")
        stories = data.get("stories") or []
        if not stories:
            raise SystemExit(f"{path.name}: no stories")
        for i, s in enumerate(stories, 1):
            for key in ("headline", "url", "facts", "slant"):
                if not s.get(key):
                    raise SystemExit(f"{path.name}: story {i} missing '{key}'")
            if not str(s["url"]).startswith("https://www.nytimes.com/"):
                raise SystemExit(f"{path.name}: story {i} url is not an nytimes.com link: {s['url']}")
            if isinstance(s["slant"], str):
                s["slant"] = [s["slant"]]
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
<link rel="stylesheet" href="{css_href}">
<link rel="alternate" type="application/rss+xml" title="{e(SITE_NAME)}" href="{home_href}feed.xml">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' fill='%230b0b0c'/%3E%3Ctext x='16' y='23' font-family='Georgia,serif' font-size='20' font-weight='bold' fill='%23dc2626' text-anchor='middle'%3ES%3C/text%3E%3C/svg%3E">
</head>
<body>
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
    <p>Independent commentary and criticism of news coverage. Not affiliated with, endorsed by, or connected to The New York Times Company. Headlines link to the original articles on nytimes.com.</p>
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
    <p class="kicker">A daily read of the paper of record</p>
    <h1><a href="{home_href}">{e(SITE_NAME)}</a></h1>
    <p class="subhead">{e(SUBHEAD)}</p>
    <div class="edition-line">
      {num_html}<strong>{e(label_for(ed))}</strong><span class="rule" aria-hidden="true"></span><span>{len(ed["stories"])} stories</span>
    </div>
  </div>
</header>"""


def story_html(i, s):
    feeds = s.get("feeds") or []
    sec = s.get("section") or ""
    if feeds:
        sec_text = " &middot; ".join(e(f) for f in feeds)
    else:
        sec_text = e(sec)
    byline = f'<span class="byline">By {e(s["byline"])}</span>' if s.get("byline") else ""
    deck = ""
    if s.get("deck"):
        deck = f'<p class="deck"><span class="deck-label">NYT summary</span>{e(s["deck"])}</p>'
    slant = "\n".join(f"      <p>{e(p)}</p>" for p in s["slant"])
    return f"""  <article class="story" id="story-{i}">
    <div class="story-meta">
      <span class="story-num">{i:02d}</span>
      <span class="sec">{sec_text}</span>
      <span class="date">{e(s.get("published", ""))}</span>
      {byline}
    </div>
    <div class="story-body">
      <h2><a href="{e(s["url"])}" target="_blank" rel="noopener noreferrer">{e(s["headline"])}</a></h2>
      {deck}
      <a class="source-link" href="{e(s["url"])}" target="_blank" rel="noopener noreferrer">Read the original on nytimes.com &rarr;</a>
      <div class="block facts">
        <h3>The Facts</h3>
        <p>{e(s["facts"])}</p>
      </div>
      <div class="block slant">
        <h3>The Slant</h3>
{slant}
      </div>
    </div>
  </article>"""


ABOUT = """<section class="about" id="about">
  <div class="wrap" style="display:contents">
  <p class="section-label">About / How It Works</p>
  <div>
    <h2>The facts first. Then the framing.</h2>
    <p>The New York Times sets the agenda for much of the political press. It also writes from a point of view. This site separates the two, every morning.</p>
    <ol class="steps">
      <li><span class="n">01</span><h3>The daily pull</h3><p>Each morning we pull the top political stories from The New York Times homepage, Politics section and U.S. section.</p></li>
      <li><span class="n">02</span><h3>The Facts</h3><p>For each story we pick, a short, neutral TL;DR of what actually happened. No adjectives doing the arguing.</p></li>
      <li><span class="n">03</span><h3>The Slant</h3><p>Then we call out the slant directly: loaded language, framing, omissions and selective sourcing, with the story&rsquo;s own words as evidence.</p></li>
    </ol>
    <div class="lookfor">
      <h3>What we look for</h3>
      <dl>
        <dt>Loaded language</dt><dd>Words that pass judgment while posing as description.</dd>
        <dt>Framing</dt><dd>Which angle leads, what the headline asserts, and whose version of events sets the terms.</dd>
        <dt>Omissions</dt><dd>Facts, context or responses that a reader would need and doesn&rsquo;t get, or gets too late.</dd>
        <dt>Selective sourcing</dt><dd>Who gets quoted, who gets the last word, and which critics are treated as authorities.</dd>
      </dl>
    </div>
    <p style="margin-top:22px">We focus on coverage of President Trump, his administration and the Republican Party, where the tilt is most consistent. We don&rsquo;t use scores or rankings. Every point is tied to the article&rsquo;s own headline, summary or text, and quotations are the Times&rsquo;s words or those of the people it quotes.</p>
  </div>
  </div>
</section>"""


def archive_list(editions, prefix, current_date=None):
    items = []
    for ed in editions:
        href = f"{prefix}editions/{ed['date']}.html"
        mark = " (latest)" if ed is editions[0] else ""
        items.append(
            f'<li><a href="{href}">{e(label_for(ed))}{mark}</a>'
            f'<span class="count">{len(ed["stories"])} stories</span></li>'
        )
    return "\n".join(items)


def edition_page(ed, editions, is_home):
    prefix = "" if is_home else "../"
    intro = ed.get("intro") or ""
    intro_html = ""
    if intro:
        intro_html = f"""<section class="edition-intro">
  <div class="wrap" style="display:contents">
    <p class="section-label">In this edition</p>
    <p>{e(intro)}</p>
  </div>
</section>"""
    stories = "\n".join(story_html(i, s) for i, s in enumerate(ed["stories"], 1))
    about = ABOUT if is_home else ABOUT.replace('id="about"', 'id="about"')
    body = f"""{masthead(ed, prefix or "./")}
<main class="wrap">
{intro_html}
<section class="stories" aria-label="Stories">
{stories}
</section>
{about}
<section class="archive" id="archive">
  <p class="section-label">Archive</p>
  <ul>
{archive_list(editions, prefix)}
  </ul>
</section>
</main>"""
    title = f"{SITE_NAME} — {label_for(ed)}" if not is_home else f"{SITE_NAME} — {SUBHEAD}"
    desc = f"{SITE_NAME}. {SUBHEAD} Daily analysis of framing, loaded language, omissions and selective sourcing in New York Times political coverage."
    return page(title, body, f"{prefix}styles.css", prefix or "./", f"{prefix}editions/index.html", desc)


def archive_index(editions):
    latest = editions[0]
    body = f"""<header class="masthead">
  <div class="wrap">
    <p class="kicker">A daily read of the paper of record</p>
    <h1><a href="../">{e(SITE_NAME)}</a></h1>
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


def rss(editions):
    items = []
    for ed in editions:
        d = datetime.strptime(ed["date"], "%Y-%m-%d").replace(hour=12, tzinfo=timezone.utc)
        link = f"{SITE_URL}/editions/{ed['date']}.html"
        heads = "; ".join(s["headline"] for s in ed["stories"])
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
    (OUT / "index.html").write_text(edition_page(editions[0], editions, True), encoding="utf-8")
    for ed in editions:
        (OUT / "editions" / f"{ed['date']}.html").write_text(edition_page(ed, editions, False), encoding="utf-8")
    (OUT / "editions" / "index.html").write_text(archive_index(editions), encoding="utf-8")
    (OUT / "feed.xml").write_text(rss(editions), encoding="utf-8")
    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n", encoding="utf-8")
    print(f"Built {len(editions)} edition(s). Latest: {editions[0]['date']} ({len(editions[0]['stories'])} stories)")
    return editions


def check(editions):
    errors = []
    index = (OUT / "index.html").read_text(encoding="utf-8")
    for needle in (SITE_NAME, SUBHEAD, 'id="about"', "About / How It Works", "The Facts", "The Slant"):
        if needle not in index:
            errors.append(f"index.html missing: {needle}")
    if "<script" in index.lower():
        errors.append("index.html contains a script tag")
    latest = editions[0]
    for s in latest["stories"]:
        if e(s["headline"]) not in index:
            errors.append(f"index.html missing headline: {s['headline']}")
        if e(s["url"]) not in index:
            errors.append(f"index.html missing url: {s['url']}")
    if index.count('<article class="story"') != len(latest["stories"]):
        errors.append("story count mismatch")
    for f in OUT.rglob("*.html"):
        text = f.read_text(encoding="utf-8")
        for href in re.findall(r'(?:href)="([^"#][^"]*)"', text):
            if href.startswith(("http://", "https://", "data:", "mailto:")):
                continue
            target = (f.parent / href.split("#")[0]).resolve()
            if href.endswith("/"):
                target = target / "index.html"
            if not target.exists():
                errors.append(f"{f.relative_to(OUT)}: broken local link {href}")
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
