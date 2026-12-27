# SLANT

**All the news fit to spin.**

Daily analysis of political coverage from The New York Times, The Washington Post, the Los Angeles Times, Politico, The Atlantic, CNN and MS NOW (MSNBC). Live site: https://nyt-slant.netlify.app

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

## Page layout

The masthead is **SLANT**, with the subhead **All the news fit to spin.**

Right under the masthead is the explainer banner: “How the left-wing mainstream media slants the truth. Daily. Here is your daily dose of bias.” Below that, the homepage opens with **In Today's Edition**, a two-column index (stacked on mobile):

- Left, **Slant Against Trump / GOP** (deep red accent)
- Right, **Slant Toward Democrats / Progressive Causes** (steel blue accent)

Each index headline links to its full analysis further down the page (`#story-against-N` or `#story-dems-N`). The index shows a compact Slant Meter. Each analysis carries a side badge, an outlet tag (New York Times, Washington Post, Los Angeles Times, Politico, The Atlantic, CNN, or MS NOW), a linked headline, a 1–10 Slant Meter, a 2–3 sentence **The Facts**, a 4–6 sentence **The Slant**, and a highlighted call-out, and a "Back to In Today's Edition" link.

## Edition format

`editions/YYYY-MM-DD.json`:

```json
{
  "date": "YYYY-MM-DD",
  "edition_label": "Saturday, December 26, 2026",
  "edition_number": 1,
  "intro": "Optional one-paragraph intro for the edition.",
  "against_gop": [
    {
      "headline": "Exact headline from the paper",
      "outlet": "New York Times",
      "url": "https://www.nytimes.com/...",
      "section": "Politics",
      "published": "December 26, 2026",
      "byline": "Reporter Name",
      "slant_meter": 8,
      "facts": "One or two sentences of neutral facts.",
      "slant": "Two to four sentences calling out the framing."
    }
  ],
  "toward_democrats": [
    {
      "headline": "Exact headline from the paper",
      "outlet": "Washington Post",
      "url": "https://www.washingtonpost.com/...",
      "slant_meter": 7,
      "facts": "One or two sentences of neutral facts.",
      "slant": "Two to four sentences calling out the framing."
    }
  ]
}
```

`outlet` must be one of `New York Times`, `Washington Post`, `Los Angeles Times`, `Politico`, `The Atlantic`, `CNN`, or `MS NOW`.

`slant_meter` is an integer from 1 to 10, where 10 is the most slanted.

Each story also needs `callout_label` (`The Big Slant` or `What They Left Out / Massaged`) and `callout_text`, rendered as a highlighted box at the bottom of The Slant. `big_slant` is accepted as an alias for `callout_text`.

`sources` is optional. If omitted, the story's `url` is used as the single source. Every URL must be a real link on `nytimes.com`, `washingtonpost.com`, `latimes.com`, `politico.com`, `theatlantic.com`, `cnn.com`, `ms.now`, or `msnbc.com`.

The older flat format, a single `stories` list, still builds as one list without the two-column index. Stories in that format still need `outlet` and `slant_meter`.

`build.py` checks that the `date` matches the filename, that every story has a headline, an allowed outlet, a source URL, facts, slant and a `slant_meter` from 1 to 10, and (with `--check`) that the output contains **SLANT**, the subhead, "In Today's Edition", both column titles, the About section, outlet tags, Slant Meter values, and every story, that every index link points to an existing analysis anchor, and that there are no broken local links.

## Publishing a daily update

1. Pull top political stories from:
   - NYT: https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml, https://rss.nytimes.com/services/xml/rss/nyt/Politics.xml, https://rss.nytimes.com/services/xml/rss/nyt/US.xml
   - Washington Post: https://feeds.washingtonpost.com/rss/politics, https://feeds.washingtonpost.com/rss/national
   - Los Angeles Times: https://www.latimes.com/politics/rss2.0.xml, https://www.latimes.com/opinion/rss2.0.xml
   - Politico
   - The Atlantic
   - CNN Politics
   - MS NOW: https://www.ms.now/feed (also check msnbc.com)
2. Write the new edition to `editions/YYYY-MM-DD.json` (use the next `edition_number`), with 5 stories in `against_gop` and 5 in `toward_democrats`.
3. Build and validate: `python3 build.py --check`
4. Commit `editions/`, `site/` and any changed source files, and push to `main`.
5. Deploy to the Netlify site (site ID `6015921f-2c3c-46b6-b25e-63142d67ef45`). The public URL stays https://nyt-slant.netlify.app.
6. Verify the live site returns HTTP 200 and shows **SLANT**.

Past editions stay available at `/editions/YYYY-MM-DD.html` and are listed on `/editions/`.
