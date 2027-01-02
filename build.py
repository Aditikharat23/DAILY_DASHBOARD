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

# Today's picks: the newest story in each section, from the sources above
seen = cache.get("seen", {})

def is_new(i):
    first = seen.setdefault(i["link"], time.time())
    return time.time() - first < 20 * 3600

def row(i, tag=""):
    badge = "🆕 " if is_new(i) else ""
    return (f'<li><a href="{esc(i["link"])}">{badge}{esc(i["title"])}</a>'
            f'<small>{esc(tag or i["source"])} · {date(i["time"])}</small></li>')

cutoff = time.time() - MAX_AGE_DAYS * 86400
body, picks = "", ""
for section, feeds in SECTIONS.items():
    # take turns between sources so one busy site does not fill the section
    queues = [sorted((i for i in entries(*f) if not i["time"] or i["time"] > cutoff),
                     key=lambda i: -i["time"]) for f in feeds]
    picked = []
    while len(picked) < PER_SECTION and any(queues):
        for q in queues:
            if q and len(picked) < PER_SECTION:
                picked.append(q.pop(0))
    rows = "".join(row(i) for i in picked)
    latest = max(picked, key=lambda i: i["time"], default=None)
    if latest and latest["time"] > time.time() - 48 * 3600:
        picks += row(latest, section + " · " + latest["source"])
    body += f"<section><h2>{section}</h2><ul>{rows or '<li>Nothing new in the last two weeks.</li>'}</ul></section>"

body = f"<section><h2>⭐ Today's picks</h2><ul>{picks or '<li>Nothing from the last two days.</li>'}</ul></section>" + body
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
textarea{box-sizing:border-box;width:100%;font:inherit;color:var(--fg);background:var(--panel);border:2px solid var(--pink);padding:.75rem}
li>div{flex:1}progress{display:block;width:100%;accent-color:var(--pink)}.num{min-width:0!important;width:4rem}
</style></head><body>
<header><h1>Command deck</h1><small>Brief updated __UPDATED__ at __CLOCK__ IST</small></header>
<nav><a href="#brief">📡 Brief</a><a href="#goals">🎯 Goals</a><a href="#calendar">🗓️ Calendar</a><a href="#diary">📓 Diary</a><a href="#projects">🚀 Projects</a><a href="#progress">📈 Progress</a></nav>

<div id="brief"><div class="grid">__VIDEOS__</div><main class="grid news">__BODY__</main>__NOTE__</div>

<div id="goals" hidden>
<form id="gform"><input name="name" placeholder="New goal or habit" required><select name="cat" class="cats"></select>
<select name="per"><option value="daily">Daily</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select>
<label>Target <input name="target" type="number" min="1" value="1" class="num"></label><input name="unit" placeholder="Unit, e.g. pages">
<select name="project" class="projs"></select><button>➕ Add goal</button></form>
<p><select id="filter"></select></p><div class="grid" id="glists"></div></div>

<div id="calendar" hidden><p><button id="prev">◀</button> <b id="month"></b> <button id="next">▶</button></p>
<div id="days"></div><h2 id="picked"></h2>
<form id="tform"><input name="name" placeholder="New task for this day" required><select name="cat" class="cats"></select>
<select name="prio"><option value="">Normal</option><option value="🔥">🔥 High</option><option value="🧊">🧊 Low</option></select>
<select name="project" class="projs"></select><button>➕ Add task</button></form><ul id="tasks"></ul></div>

<div id="diary" hidden><p><input type="date" id="ddate"> <select id="mood"><option value="">Mood</option><option>🤩</option><option>🙂</option><option>😐</option><option>😮‍💨</option><option>😞</option></select></p>
<textarea id="entry" rows="8" placeholder="What happened today? What did you learn?"></textarea>
<h2>🔗 Linked to this day</h2><ul id="links"></ul><h2>📚 Past entries</h2><ul id="past"></ul></div>

<div id="projects" hidden><form id="pform"><input name="name" placeholder="New project" required><select name="cat" class="cats"></select>
<label>Due <input type="date" name="due"></label><button>🚀 Add project</button></form>
<p><small>Link goals and tasks to a project when you add them in Goals or Calendar, or use the buttons below.</small></p><div class="grid" id="plist"></div></div>

<div id="progress" hidden><p><select id="what"></select> <select id="range"><option value="14">14 days</option><option value="30" selected>30 days</option><option value="90">90 days</option><option value="365">1 year</option></select></p>
<div id="chart"></div><small>Bars: completed each day (each week for 1 year). Line: running total.</small></div>

<footer><p>🔒 Your entries are saved in this browser only.
<button id="save">Download backup</button> <label>Restore backup <input type="file" id="load" accept=".json"></label></p></footer>
<script>
const $=id=>document.getElementById(id), KEY="deck-v1";
const CATS={health:"💪 Health",knowledge:"🧠 Knowledge",skill:"🛠️ Skills",work:"💼 Work",money:"💰 Money",creative:"🎨 Creative",people:"🤝 Relationships",personal:"🌱 Personal"};
const PAGES=["brief","goals","calendar","diary","projects","progress"], LEN={daily:10,monthly:7,yearly:4};
const uid=()=>Math.random().toString(36).slice(2,9);
const iso=d=>d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0");
const today=()=>iso(new Date());
const fix=d=>{d.diary??={};d.projects??=[];
 d.goals.forEach(g=>{g.id??=uid();g.cat??="personal";g.target??=1;g.log??=g.per=="daily"?{...g.done}:{}});
 Object.values(d.tasks).flat().forEach(t=>{t.id??=uid();t.cat??="personal"});return d};
let data={goals:[],tasks:{}};
try{data=JSON.parse(localStorage.getItem(KEY))||data}catch(e){}
fix(data);
let view=new Date(), sel=today();
const persist=()=>{try{localStorage.setItem(KEY,JSON.stringify(data))}catch(e){alert("This browser could not save your change.")}};
const store=()=>{persist();draw()};
const el=(tag,props={},...kids)=>{const n=Object.assign(document.createElement(tag),props);n.append(...kids);return n};
const btn=(text,onclick,title)=>el("button",{type:"button",textContent:text,onclick,title:title||text,className:"x"});
const opts=(s,list)=>{const v=s.value;s.replaceChildren(...list.map(([value,textContent])=>el("option",{value,textContent})));if(list.some(o=>o[0]==v))s.value=v};
const allTasks=()=>Object.entries(data.tasks).flatMap(([day,l])=>l.map(t=>({t,day,l})));
const tools=(item,list)=>[btn("✏️",()=>{const n=prompt("Rename",item.name);if(n){item.name=n;store()}},"Rename"),
 btn("🗑️",()=>{if(confirm("Delete "+item.name+"?")){list.splice(list.indexOf(item),1);store()}},"Delete")];
const proj=id=>{const p=data.projects.find(p=>p.id==id);return p?" · 🚀 "+p.name:""};

function back(d,p){const n=new Date(d);
 if(p=="daily")n.setDate(n.getDate()-1);else if(p=="monthly")n.setMonth(n.getMonth()-1,1);else n.setFullYear(n.getFullYear()-1,0,1);return n}
const key=(g,d)=>iso(d).slice(0,LEN[g.per]), met=(g,k)=>(g.done[k]||0)>=g.target;
function streak(g){let d=new Date(),c=0;if(!met(g,key(g,d)))d=back(d,g.per);while(met(g,key(g,d))){c++;d=back(d,g.per)}return c}
function bump(g,n){const k=key(g,new Date()),day=today();
 g.done[k]=Math.max(0,(g.done[k]||0)+n);g.log[day]=Math.max(0,(g.log[day]||0)+n);store()}

function goalRow(g){const k=key(g,new Date()),v=g.done[k]||0;
 return el("li",{},el("span",{textContent:met(g,k)?"✅":CATS[g.cat].split(" ")[0]}),
  el("div",{},el("span",{textContent:g.name}),el("progress",{max:g.target,value:v}),
   el("small",{textContent:v+"/"+g.target+" "+(g.unit||"")+" · "+g.per+" · ⚡ "+streak(g)+" streak"+proj(g.project)})),
  btn("➖",()=>bump(g,-Math.min(1,v)),"Subtract one"),btn("➕",()=>bump(g,1),"Add one"),...tools(g,data.goals))}
function taskRow(t,list,day){
 return el("li",{},el("input",{type:"checkbox",checked:!!t.done,ariaLabel:t.name,onchange:()=>{t.done=!t.done;store()}}),
  el("div",{},el("span",{className:t.done?"done":"",textContent:(t.prio||"")+" "+t.name}),
   el("small",{textContent:CATS[t.cat]+(day?" · "+day:"")+proj(t.project)})),...tools(t,list))}

function draw(){
 const cats=Object.entries(CATS), ps=data.projects.map(p=>[p.id,p.name]);
 document.querySelectorAll(".cats").forEach(s=>opts(s,cats));
 document.querySelectorAll(".projs").forEach(s=>opts(s,[["","No project"],...ps]));
 opts($("filter"),[["","All categories"],...cats]);
 $("glists").replaceChildren(...["daily","monthly","yearly"].map(p=>{
  const l=data.goals.filter(g=>g.per==p&&(!$("filter").value||g.cat==$("filter").value));
  return el("section",{},el("h2",{textContent:p.toUpperCase()+" "+l.filter(g=>met(g,key(g,new Date()))).length+"/"+l.length}),el("ul",{},...l.map(goalRow)))}));

 const y=view.getFullYear(),m=view.getMonth();
 $("month").textContent=view.toLocaleDateString("en-IN",{month:"long",year:"numeric"});
 const cells=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"].map(x=>el("small",{textContent:x}));
 for(let i=(new Date(y,m,1).getDay()+6)%7;i>0;i--)cells.push(el("span"));
 for(let d=1;d<=new Date(y,m+1,0).getDate();d++){const k=iso(new Date(y,m,d)),n=(data.tasks[k]||[]).filter(t=>!t.done).length;
  cells.push(el("button",{className:(k==sel?"sel ":"")+(k==today()?"today":""),onclick:()=>{sel=k;draw()}},String(d),
   el("small",{textContent:(n?"⚔️"+n:"")+(data.diary[k]?" 📓":"")})))}
 $("days").replaceChildren(...cells);
 $("picked").textContent="Tasks for "+sel;
 const ts=data.tasks[sel]||[];$("tasks").replaceChildren(...ts.map(t=>taskRow(t,ts)));
 drawDiary();

 $("plist").replaceChildren(...data.projects.map(p=>{
  const mine=allTasks().filter(x=>x.t.project==p.id),done=mine.filter(x=>x.t.done).length;
  return el("section",{},el("h2",{textContent:p.name}),
   el("small",{textContent:CATS[p.cat]+(p.due?" · ⏳ "+p.due:"")+" · "+done+"/"+mine.length+" tasks done"}),
   el("progress",{max:mine.length||1,value:done}),
   el("ul",{},...data.goals.filter(g=>g.project==p.id).map(goalRow),...mine.map(x=>taskRow(x.t,x.l,x.day))),
   btn("➕ Task today",()=>{const name=prompt("Task name");if(name){(data.tasks[today()]??=[]).push({id:uid(),name,cat:p.cat,project:p.id});store()}}),
   btn("➕ Daily goal",()=>{const name=prompt("Goal name");if(name){data.goals.push({id:uid(),name,cat:p.cat,per:"daily",target:1,done:{},log:{},project:p.id});store()}}),
   ...tools(p,data.projects))}));

 opts($("what"),[["all","Everything"],...cats.map(([k,v])=>["cat:"+k,v]),...ps.map(([k,v])=>["project:"+k,"🚀 "+v]),...data.goals.map(g=>["id:"+g.id,"🎯 "+g.name])]);
 chart();
}
function drawDiary(){
 const day=$("ddate").value, e=data.diary[day]||{links:[]};
 $("entry").value=e.text||"";$("mood").value=e.mood||"";
 const items=[...data.goals.map(g=>[g.id,"🎯 "+g.name]),...allTasks().filter(x=>x.day==day||e.links.includes(x.t.id)).map(x=>[x.t.id,"⚔️ "+x.t.name])];
 $("links").replaceChildren(...items.map(([id,name])=>el("li",{},el("input",{type:"checkbox",checked:e.links.includes(id),ariaLabel:name,
  onchange:ev=>{const n=entry();n.links=ev.target.checked?[...n.links,id]:n.links.filter(x=>x!=id);store()}}),name)));
 $("past").replaceChildren(...Object.keys(data.diary).sort().reverse().map(k=>el("li",{},
  btn(k+" "+(data.diary[k].mood||""),()=>{$("ddate").value=k;drawDiary()}),el("small",{textContent:(data.diary[k].text||"").slice(0,80)}))));
}
const entry=()=>data.diary[$("ddate").value]??={links:[]};

function chart(){
 const [type,id]=$("what").value.split(":"), n=+$("range").value, step=n>90?7:1;
 const match=x=>type=="all"||(type=="cat"&&x.cat==id)||(type=="project"&&x.project==id)||(type=="id"&&x.id==id);
 const goals=data.goals.filter(match), tasks=allTasks().filter(x=>match(x.t)&&x.t.done);
 const vals=Array(Math.ceil(n/step)).fill(0);
 for(let i=0;i<n;i++){const d=new Date();d.setDate(d.getDate()-(n-1-i));const k=iso(d);
  vals[Math.floor(i/step)]+=goals.reduce((s,g)=>s+(g.log[k]||0),0)+tasks.filter(x=>x.day==k).length}
 const max=Math.max(1,...vals), total=vals.reduce((a,b)=>a+b,0), w=600/vals.length;let run=0;
 const bars=vals.map((v,i)=>`<rect x="${i*w+1}" y="${220-v/max*200}" width="${w-2}" height="${v/max*200}" fill="#29f0ff"/>`).join("");
 const line=vals.map((v,i)=>{run+=v;return (i*w+w/2)+","+(220-run/(total||1)*200)}).join(" ");
 $("chart").innerHTML=`<p>🏆 Total: ${total} · best bar: ${total?max:0}</p><svg viewBox="0 0 600 224" width="100%" role="img" aria-label="Progress over time">${bars}<polyline points="${line}" fill="none" stroke="#ff2bd6" stroke-width="3"/><path d="M0 221H600" stroke="#a999c4"/></svg>`;
}
const onAdd=(form,add)=>$(form).onsubmit=e=>{e.preventDefault();add({id:uid(),...Object.fromEntries(new FormData(e.target))});e.target.reset();store()};
onAdd("gform",g=>data.goals.push({...g,target:+g.target||1,done:{},log:{}}));
onAdd("tform",t=>(data.tasks[sel]??=[]).push(t));
onAdd("pform",p=>data.projects.push(p));
$("filter").onchange=draw;$("what").onchange=$("range").onchange=chart;
$("ddate").value=today();$("ddate").onchange=drawDiary;
$("entry").oninput=()=>{entry().text=$("entry").value;persist()};
$("mood").onchange=()=>{entry().mood=$("mood").value;store()};
$("prev").onclick=()=>{view=new Date(view.getFullYear(),view.getMonth()-1,1);draw()};
$("next").onclick=()=>{view=new Date(view.getFullYear(),view.getMonth()+1,1);draw()};
$("save").onclick=()=>el("a",{href:URL.createObjectURL(new Blob([JSON.stringify(data)])),download:"deck-backup.json"}).click();
$("load").onchange=async e=>{try{const d=JSON.parse(await e.target.files[0].text());
 if(!Array.isArray(d.goals)||!d.tasks)throw 0;
 if(confirm("Replace everything here with this backup?")){data=fix(d);store()}}catch(x){alert("That file is not a valid backup.")}};
function route(){const h=location.hash.slice(1),p=PAGES.includes(h)?h:"brief";
 PAGES.forEach(i=>$(i).hidden=i!=p);
 document.querySelectorAll("nav a").forEach(a=>a.hash=="#"+p?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"));draw()}
onhashchange=route;route();
</script></body></html>"""

page = (TEMPLATE.replace("__UPDATED__", date(time.time())).replace("__VIDEOS__", videos)
        .replace("__CLOCK__", datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%H:%M"))
        .replace("__BODY__", body).replace("__NOTE__", note))

open("index.html", "w", encoding="utf-8").write(page)
cache["seen"] = {k: v for k, v in seen.items() if time.time() - v < 30 * 86400}
json.dump(cache, open("cache.json", "w"))
