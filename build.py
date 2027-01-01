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
TEMPLATE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Command deck</title>
<link href="https://fonts.googleapis.com/css2?family=Chakra+Petch:wght@400;600&family=Rubik+Glitch&display=swap" rel="stylesheet">
<style>
:root{color-scheme:dark;--bg:#120b1c;--panel:#1d1330;--fg:#f3eefc;--mute:#a999c4;--pink:#ff2bd6;--acid:#e6ff3a;--cyan:#29f0ff}
body{margin:0 auto;max-width:68rem;padding:1.25rem;color:var(--fg);font:16px/1.5 "Chakra Petch",sans-serif;background:var(--bg) repeating-linear-gradient(115deg,transparent 0 38px,#ffffff06 38px 40px)}
h1{font:400 clamp(2.4rem,9vw,4.5rem)/1 "Rubik Glitch",cursive;margin:0;color:var(--acid);text-shadow:4px 3px 0 var(--pink)}
h2{display:inline-block;background:var(--pink);color:var(--bg);padding:.1rem .7rem;font-size:1.15rem;transform:rotate(-1deg)}
nav{display:flex;flex-wrap:wrap;gap:.6rem;margin:1.25rem 0}
nav a{padding:.45rem 1.1rem;border:2px solid var(--cyan);color:var(--cyan);transform:skew(-9deg);font-weight:600}
nav a[aria-current]{background:var(--acid);border-color:var(--acid);color:var(--bg);box-shadow:5px 5px 0 var(--pink)}
a{color:var(--cyan);text-decoration:none}a:hover{text-decoration:underline}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(17rem,1fr));gap:0 1.75rem;align-items:start}
figure{margin:0 0 1rem}iframe{width:100%;aspect-ratio:16/9;border:2px solid var(--pink)}
ul{list-style:none;padding:0}li{display:flex;gap:.6rem;align-items:center;padding:.55rem 0;border-bottom:1px dashed #5b4580}
.news li{display:block}small,footer{color:var(--mute)}small{display:block}
input,select,button{font:inherit;color:var(--fg);background:var(--panel);border:2px solid #5b4580;padding:.4rem .6rem}
input[type=checkbox]{width:1.2rem;height:1.2rem;accent-color:var(--acid)}
button{cursor:pointer;border-color:var(--cyan)}:focus-visible{outline:3px solid var(--acid)}
form{display:flex;flex-wrap:wrap;gap:.5rem}form input{flex:1;min-width:10rem}
.x{margin-left:auto;border:0;background:none;color:var(--mute)}.done{text-decoration:line-through;color:var(--mute)}
#days{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
#days button{min-height:3.6rem;padding:.25rem;text-align:left;vertical-align:top;border-color:#3a2a58}
#days button.today{border-color:var(--acid)}#days button.sel{background:var(--pink);color:var(--bg)}
#days small{color:inherit}
</style></head><body>
<header><h1>Command deck</h1><small>Brief updated __UPDATED__</small></header>
<nav><a href="#brief">Daily brief</a><a href="#goals">Goals and habits</a><a href="#calendar">Calendar</a></nav>

<div id="brief"><div class="grid">__VIDEOS__</div><main class="grid news">__BODY__</main>__NOTE__</div>

<div id="goals" hidden>
<form id="gform"><input id="gname" placeholder="New goal or habit" required>
<select id="gper"><option value="daily">Daily</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select><button>Add goal</button></form>
<div class="grid" id="glists"></div></div>

<div id="calendar" hidden>
<p><button id="prev">Previous</button> <b id="month"></b> <button id="next">Next</button></p>
<div id="days"></div><h2 id="picked"></h2>
<form id="tform"><input id="tname" placeholder="New task for this day" required><button>Add task</button></form>
<ul id="tasks"></ul></div>

<footer><p>Goals and tasks are saved in this browser only.
<button id="save">Download backup</button> <label>Restore backup <input type="file" id="load" accept=".json"></label></p></footer>
<script>
const $=id=>document.getElementById(id), KEY="deck-v1";
let data={goals:[],tasks:{}};
try{data=JSON.parse(localStorage.getItem(KEY))||data}catch(e){}
const store=()=>{try{localStorage.setItem(KEY,JSON.stringify(data))}catch(e){alert("This browser could not save your change.")}draw()};
const el=(tag,props={},...kids)=>{const n=Object.assign(document.createElement(tag),props);n.append(...kids);return n};
const iso=d=>d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
const LEN={daily:10,monthly:7,yearly:4};
let view=new Date(), sel=iso(new Date());

function back(d,p){const n=new Date(d);
 if(p=="daily")n.setDate(n.getDate()-1);else if(p=="monthly")n.setMonth(n.getMonth()-1,1);else n.setFullYear(n.getFullYear()-1,0,1);return n}
function streak(g){let d=new Date(),c=0;const k=()=>iso(d).slice(0,LEN[g.per]);
 if(!g.done[k()])d=back(d,g.per);
 while(g.done[k()]){c++;d=back(d,g.per)}return c}
function row(text,checked,toggle,remove,extra){
 const box=el("input",{type:"checkbox",checked,onchange:toggle,ariaLabel:text});
 const del=el("button",{className:"x",textContent:"Delete",onclick:()=>{if(confirm("Delete "+text+"?")){remove();store()}}});
 return el("li",{},box,el("span",{className:checked?"done":"",textContent:text}),el("small",{textContent:extra||""}),del)}

function draw(){
 $("glists").replaceChildren(...["daily","monthly","yearly"].map(p=>{
  const k=iso(new Date()).slice(0,LEN[p]), list=data.goals.filter(g=>g.per==p);
  const done=list.filter(g=>g.done[k]).length;
  const unit={daily:"day",monthly:"month",yearly:"year"}[p];
  return el("section",{},el("h2",{textContent:p[0].toUpperCase()+p.slice(1)+" "+done+"/"+list.length}),
   el("ul",{},...list.map(g=>row(g.name,!!g.done[k],()=>{g.done[k]?delete g.done[k]:g.done[k]=1;store()},
    ()=>data.goals.splice(data.goals.indexOf(g),1),streak(g)+" "+unit+" streak"))))}));
 const y=view.getFullYear(), m=view.getMonth();
 $("month").textContent=view.toLocaleDateString("en-IN",{month:"long",year:"numeric"});
 const cells=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map(t=>el("small",{textContent:t}));
 for(let i=(new Date(y,m,1).getDay()+6)%7;i>0;i--)cells.push(el("span"));
 for(let d=1;d<=new Date(y,m+1,0).getDate();d++){
  const k=iso(new Date(y,m,d)), open=(data.tasks[k]||[]).filter(t=>!t.done).length;
  cells.push(el("button",{className:(k==sel?"sel ":"")+(k==iso(new Date())?"today":""),onclick:()=>{sel=k;draw()}},
   String(d),el("small",{textContent:open?open+" open":""})))}
 $("days").replaceChildren(...cells);
 $("picked").textContent="Tasks for "+sel;
 const ts=data.tasks[sel]||[];
 $("tasks").replaceChildren(...ts.map(t=>row(t.name,t.done,()=>{t.done=!t.done;store()},()=>ts.splice(ts.indexOf(t),1))))}

$("gform").onsubmit=e=>{e.preventDefault();data.goals.push({name:$("gname").value,per:$("gper").value,done:{}});$("gname").value="";store()};
$("tform").onsubmit=e=>{e.preventDefault();(data.tasks[sel]??=[]).push({name:$("tname").value,done:false});$("tname").value="";store()};
$("prev").onclick=()=>{view=new Date(view.getFullYear(),view.getMonth()-1,1);draw()};
$("next").onclick=()=>{view=new Date(view.getFullYear(),view.getMonth()+1,1);draw()};
$("save").onclick=()=>el("a",{href:URL.createObjectURL(new Blob([JSON.stringify(data)])),download:"deck-backup.json"}).click();
$("load").onchange=async e=>{try{const d=JSON.parse(await e.target.files[0].text());
 if(!Array.isArray(d.goals)||!d.tasks)throw 0;
 if(confirm("Replace current goals and tasks with this backup?")){data=d;store()}}catch(x){alert("That file is not a valid backup.")}};
function route(){const p=["goals","calendar"].includes(location.hash.slice(1))?location.hash.slice(1):"brief";
 ["brief","goals","calendar"].forEach(i=>$(i).hidden=i!=p);
 document.querySelectorAll("nav a").forEach(a=>a.hash=="#"+p?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"))}
onhashchange=route;route();draw();
</script></body></html>"""

page = (TEMPLATE.replace("__UPDATED__", date(time.time())).replace("__VIDEOS__", videos)
        .replace("__BODY__", body).replace("__NOTE__", note))

open("index.html", "w", encoding="utf-8").write(page)
json.dump(cache, open("cache.json", "w"))
