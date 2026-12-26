# The New York Times Slant

**All the news fit to spin.**

Daily analysis of New York Times political coverage. Live site: https://nyt-slant.netlify.app

## How the site is built

Each day's edition is a JSON file. `build.py` turns every edition into plain HTML/CSS in `site/`, which is what Netlify publishes. No JavaScript, no dependencies beyond Python 3.

```
.
├── editions/
│   └── YYYY-MM-DD.json     # one file per daily edition (source of truth)
├── assets/
│   └── styles.css          # site stylesheet (copied into site/ on build)
├── site/                   # generated output, published by Netlify
│   ├── index.html          # latest edition
│   ├── styles.css
│   ├── feed.xml            # RSS feed of editions
│   ├── robots.txt
│   └── editions/
│       ├── index.html      # archive list
│       └── YYYY-MM-DD.html # one page per edition
├── build.py                # generator
├── netlify.toml            # publish = "site", build command = python3 build.py
└── README.md
```

## Edition format

`editions/YYYY-MM-DD.json`:

```json
{
  "date": "YYYY-MM-DD",
  "edition_label": "Saturday, December 26, 2026",
  "edition_number": 1,
  "intro": "Optional one-paragraph intro for the edition.",
  "stories": [
    {
      "headline": "Exact NYT headline",
      "url": "https://www.nytimes.com/...",
      "section": "Politics",
      "feeds": ["Homepage", "Politics", "U.S."],
      "published": "December 26, 2026",
      "byline": "Reporter Name",
      "deck": "The NYT summary line under the headline",
      "facts": "Neutral TL;DR of what happened.",
      "slant": ["First paragraph of the slant breakdown.", "Second paragraph."]
    }
  ]
}
```

`build.py` checks that the `date` matches the filename, that every story has a headline, an nytimes.com URL, facts and slant, and (with `--check`) that the output contains the masthead, subhead, About section and every story, with no broken local links.

## Publishing a daily update

1. Pull the day's top political stories from the NYT Homepage, Politics and U.S. RSS feeds:
   - https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml
   - https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml
   - https://rss.nytimes.com/services/xml/rss/nyt/US.xml
2. Write the new edition to `editions/YYYY-MM-DD.json` (use the next `edition_number`).
3. Build and validate: `python3 build.py --check`
4. Commit `editions/`, `site/` and any changed source files, and push to `main`.
5. Deploy `site/` to the Netlify site `nyt-slant` (site ID `6015921f-2c3c-46b6-b25e-63142d67ef45`).
6. Verify https://nyt-slant.netlify.app returns HTTP 200 and shows the new edition date.

Past editions stay available at `/editions/YYYY-MM-DD.html` and are listed on `/editions/`.
