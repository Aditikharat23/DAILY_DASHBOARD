"""Builds index.html from public RSS feeds. Run: python build.py"""
import calendar, html, json, re, time, urllib.request
from datetime import datetime, timedelta, timezone
import feedparser

UA = {"User-Agent": "Mozilla/5.0 (personal dashboard)", "Cookie": "CONSENT=YES+1"}
PER_SECTION = 6
MAX_AGE_DAYS = 14

# Add, remove or swap sources here
SECTIONS = {
    "Deep tech and funding": [
        ("IEEE Spectrum", "https://spectrum.ieee.org/feeds/feed.rss"),
        ("MIT Technology Review", "https://www.technologyreview.com/feed/"),
        ("TechCrunch Venture", "https://techcrunch.com/category/venture/feed/"),
        ("Inc42", "https://inc42.com/feed/"),
    ],
    "Physics and applied physics": [
        ("Physics World", "https://physicsworld.com/feed/"),
        ("APS Physics", "https://feeds.aps.org/rss/recent/physics.xml"),
        ("arXiv applied physics", "https://rss.arxiv.org/rss/physics.app-ph"),
    ],
    "Space": [("SpaceNews", "https://spacenews.com/feed/")],
    "Climate": [
        ("Carbon Brief", "https://www.carbonbrief.org/feed/"),
        ("Canary Media", "https://www.canarymedia.com/rss.rss"),
        ("CTVC", "https://www.ctvc.co/rss/"),
    ],
    "Supply chain": [("Supply Chain Dive", "https://www.supplychaindive.com/feeds/news/")],
    "Economics and markets": [
        ("The Daily Brief", "https://thedailybrief.zerodha.com/feed"),
        ("NBER new papers", "https://www.nber.org/rss/new.xml"),
    ],
}
# (label, channel page, word the title must contain)
VIDEOS = [
    ("YC Paper Club", "https://www.youtube.com/@ycombinator", "paper club"),
    ("Markets by Zerodha", "https://www.youtube.com/@marketsbyzerodha", ""),
]

failed = []
esc = lambda s: html.escape(str(s), quote=True)

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()

def entries(name, url):
    try:
        found = feedparser.parse(get(url)).entries
        if not found:
            raise ValueError("empty feed")
    except Exception as e:
        print(f"{name}: {e}")
        failed.append(name)
        return []
    out = []
    for e in found:
        t = e.get("published_parsed") or e.get("updated_parsed")
        link = e.get("link", "")
        if link.startswith("https://"):
            out.append({"title": e.get("title", "Untitled"), "link": link, "source": name,
                        "time": calendar.timegm(t) if t else 0, "id": e.get("yt_videoid", "")})
    return out

def latest_video(label, page, word):
    try:
        text = get(page).decode("utf-8", "ignore")
        cid = re.search(r'(?:channel_id=|"externalId":"|/channel/)(UC[\w-]{22})', text).group(1)
    except Exception as e:
        print(f"{label}: {e}")
        failed.append(label)
        return None
    items = entries(label, f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    return next((i for i in items if word in i["title"].lower()), None)

def date(ts):
    ist = timezone(timedelta(hours=5, minutes=30))
    return datetime.fromtimestamp(ts, ist).strftime("%d %b") if ts else ""

try:
    cache = json.load(open("cache.json"))
except Exception:
    cache = {}

videos = ""
for label, page, word in VIDEOS:
    v = latest_video(label, page, word) or cache.get(label)
    if v:
        cache[label] = v
        videos += (f'<figure><iframe src="https://www.youtube-nocookie.com/embed/{esc(v["id"])}" '
                   f'title="{esc(v["title"])}" allowfullscreen loading="lazy"></iframe>'
                   f'<figcaption><b>{esc(label)}</b>, {date(v["time"])}<br>'
                   f'<a href="{esc(v["link"])}">{esc(v["title"])}</a></figcaption></figure>')
    else:
        videos += f'<p><a href="{page}/videos">Open {esc(label)} on YouTube</a></p>'

cutoff = time.time() - MAX_AGE_DAYS * 86400
body = ""
for section, feeds in SECTIONS.items():
    # take turns between sources so one busy site does not fill the section
    queues = [sorted((i for i in entries(*f) if not i["time"] or i["time"] > cutoff),
                     key=lambda i: -i["time"]) for f in feeds]
    picked = []
    while len(picked) < PER_SECTION and any(queues):
        for q in queues:
            if q and len(picked) < PER_SECTION:
                picked.append(q.pop(0))
    rows = "".join(f'<li><a href="{esc(i["link"])}">{esc(i["title"])}</a>'
                   f'<small>{esc(i["source"])} {date(i["time"])}</small></li>' for i in picked)
    body += f"<section><h2>{section}</h2><ul>{rows or '<li>Nothing new in the last two weeks.</li>'}</ul></section>"

note = f"<footer>Could not load today: {esc(', '.join(failed))}.</footer>" if failed else ""
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Deep tech daily</title>
<style>
:root{{color-scheme:light dark;--bg:#f3f6f8;--fg:#14232e;--mute:#566975;--line:#c5d1d8;--link:#0b5c8a}}
@media(prefers-color-scheme:dark){{:root{{--bg:#0e1a24;--fg:#e4edf2;--mute:#93a7b5;--line:#2b4050;--link:#7cc4ee}}}}
body{{margin:0 auto;max-width:68rem;padding:1.5rem;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}}
h1{{font:600 2.2rem/1.1 Georgia,serif;margin:0}} h2{{font:600 1.25rem Georgia,serif;border-top:2px solid var(--fg);padding-top:.5rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(18rem,1fr));gap:0 2rem}}
figure{{margin:1.5rem 0 0}} iframe{{width:100%;aspect-ratio:16/9;border:0}}
a{{color:var(--link);text-decoration:none}} a:hover,a:focus{{text-decoration:underline}}
ul{{list-style:none;padding:0}} li{{padding:.6rem 0;border-bottom:1px solid var(--line)}}
small,header p,footer{{color:var(--mute)}} small{{display:block}}
</style></head><body>
<header><h1>Deep tech daily</h1><p>Updated {date(time.time())}</p></header>
<div class="grid">{videos}</div><main class="grid">{body}</main>{note}</body></html>"""

open("index.html", "w", encoding="utf-8").write(page)
json.dump(cache, open("cache.json", "w"))
