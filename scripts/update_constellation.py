"""Create a GitHub-safe animated contribution calendar from public GitHub data."""
import argparse
import datetime as dt
import html
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import re
from urllib.request import Request, urlopen
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
USER = "anshhgottacode"
BG = "#0d1019"
COLORS = ["#262e3b", "#657387", "#8c9aab", "#b7c4d3", "#f1f4fa"]


class CalendarParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tips = {}
        self.tip = None
        self.text = []

    def handle_starttag(self, tag, attributes):
        a = dict(attributes)
        if tag == "td" and a.get("data-date") and a.get("data-level") is not None and a.get("id"):
            self.days[a["id"]] = (a["data-date"], int(a["data-level"]))
        if tag == "tool-tip" and a.get("for"):
            self.tip, self.text = a["for"], []

    def handle_data(self, data):
        if self.tip:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "tool-tip" and self.tip:
            self.tips[self.tip] = " ".join(self.text).strip()
            self.tip = None

    def activity(self):
        rows = []
        for key, (date, level) in self.days.items():
            text = self.tips.get(key, "")
            match = re.search(r"([\d,]+) contribution", text)
            if match:
                count = int(match.group(1).replace(",", ""))
            elif "No contributions" in text:
                count = 0
            else:
                raise ValueError("GitHub changed its calendar tooltip markup; refusing to replace the existing image.")
            rows.append([date, count, level])
        return sorted(rows)


def get(url):
    request = Request(url, headers={"User-Agent": "ansh-profile-constellation/1.0", "Accept-Language": "en-US,en;q=0.9"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def fetch():
    parser = CalendarParser()
    parser.feed(get(f"https://github.com/users/{USER}/contributions"))
    activity = parser.activity()
    if not 350 <= len(activity) <= 380 or len({a[0] for a in activity}) != len(activity):
        raise ValueError("Unexpected contribution calendar size. Existing GIF will be preserved.")
    profile = json.loads(get(f"https://api.github.com/users/{USER}"))
    repos = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&sort=updated"))
    if not isinstance(repos, list):
        raise ValueError("Invalid public repository response")
    return {"activity": activity, "contributions": sum(r[1] for r in activity),
            "repos": profile["public_repos"], "followers": profile["followers"],
            "stars": sum(r["stargazers_count"] for r in repos if not r["fork"])}


def mix(a, b, k):
    a, b = tuple(bytes.fromhex(a[1:])), tuple(bytes.fromhex(b[1:]))
    return tuple(round(x*(1-k)+y*k) for x, y in zip(a,b))


def clamp(v):
    return min(1,max(0,v))


def smooth(v):
    v=clamp(v)
    return v*v*(3-2*v)


def render(data, output):
    rows=sorted(data["activity"])
    start=dt.date.fromisoformat(rows[0][0])
    end=dt.date.fromisoformat(rows[-1][0])
    weeks=(end-start).days//7+1
    if not 50 <= weeks <= 55:
        raise ValueError("Unexpected week count")
    W,H=960,266
    left,top,step,size=30,116,17,13
    if weeks>53: step=16
    font=ImageFont.load_default(size=17)
    small=ImageFont.load_default(size=14)
    bold=ImageFont.load_default(size=23)
    positions=[]
    for date,count,level in rows:
        day=dt.date.fromisoformat(date)
        offset=(day-start).days
        x=left+(offset//7)*step
        y=top+(offset%7)*step
        positions.append((day,count,level,x,y))
    active=[(x+size//2,y+size//2,day,level) for day,count,level,x,y in positions if count>0]
    edges=[(a,b) for a,b in zip(active,active[1:]) if (b[2]-a[2]).days<=49]
    frames=[]
    for i in range(90):
        t=i*.2
        strength=smooth((t-.6)/2.1)*(1-smooth((t-14.6)/2.7))
        img=Image.new("RGB",(W,H),BG)
        draw=ImageDraw.Draw(img)
        # A sparse, fixed pixel starfield echoes the profile's other panels.
        for sx,sy in [(90,18),(415,31),(581,12),(804,42),(907,78),(167,86),(532,246),(699,254),(242,250)]:
            draw.rectangle((sx,sy,sx+1,sy+1),fill="#192230")
        draw.rectangle((32,29,42,39),fill="#31564b")
        draw.rectangle((30,27,39,36),fill="#89c4b0")
        draw.text((51,20),"Activity",font=ImageFont.load_default(size=21),fill="#e4e7ef")
        label="GitHub profile"
        draw.text((928-draw.textlength(label,font=small),24),label,font=small,fill="#b4bbc9")
        metrics=[(data['contributions'],'contributions'),(data['repos'],'public repos'),(data['followers'],'followers'),(data['stars'],'stars')]
        x=30
        for n,label in metrics:
            label = label.rstrip('s') if n==1 and label in ('followers','stars') else label
            draw.text((x,55),str(n),font=bold,fill="#e7edf6")
            advance=draw.textlength(str(n),font=bold)+8
            draw.text((x+advance,61),label,font=small,fill="#aab7c8")
            x+=advance+draw.textlength(label,font=small)+34
        last_month=None; last_week=-3
        for day,count,level,x,y in positions:
            week=(day-start).days//7
            if day.month!=last_month:
                last_month=day.month
                if day.day<=7 and week-last_week>=3 and week<=weeks-2:
                    draw.text((x,94),day.strftime("%b"),font=small,fill="#8d9bae")
                    last_week=week
            draw.rectangle((x,y,x+size-1,y+size-1),fill=mix(COLORS[level],BG,strength*(.72 if level==0 else .55)))
        progress=clamp((t-1.1)/7.8)
        for j,(a,b) in enumerate(edges):
            p=smooth(progress*len(edges)-j)
            if p<=0:continue
            x1,y1=a[:2]; x2,y2=b[:2]
            stop=(round(x1+(x2-x1)*p),round(y1+(y2-y1)*p))
            draw.line((x1,y1,*stop),fill=mix("#a6cff4",BG,1-strength*.85),width=1)
        for j,(x,y,day,level) in enumerate(active):
            a=smooth((t-.5-j*.2)/1.5)*(1-smooth((t-14.6)/2.7))
            if a<=0:continue
            r=5 if level>=3 else 3
            color="#ffe0a1" if level>=3 else "#a2d3f8"
            glow=mix(color,BG,1-a*(.75+.25*math.sin(t*3+j*1.9)))
            draw.line((x-r,y,x+r,y),fill=glow,width=1)
            draw.line((x,y-r,x,y+r),fill=glow,width=1)
            draw.rectangle((x-1,y-1,x+1,y+1),fill=mix("#fff4d6" if level>=3 else "#eaf7ff",BG,1-a))
        draw.text((30,245),f"{start:%b %Y} - {end:%b %Y}  ·  GitHub snapshot {end:%d %b %Y}",font=small,fill="#aab7c8")
        draw.text((790,245),"Less",font=small,fill="#aab7c8")
        for j,c in enumerate(COLORS):
            draw.rectangle((826+j*14,245,836+j*14,255),fill=c)
        draw.text((900,245),"More",font=small,fill="#aab7c8")
        frames.append(img)
    output.parent.mkdir(parents=True,exist_ok=True)
    temp=output.with_suffix(".tmp.gif")
    frames[0].save(temp,save_all=True,append_images=frames[1:],duration=200,loop=0,optimize=True)
    # Validate before replacing existing asset.
    with Image.open(temp) as check:
        assert check.size==(W,H) and check.n_frames>1
    temp.replace(output)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--snapshot",type=Path,help="Render from an existing JSON snapshot rather than GitHub")
    ap.add_argument("--output",type=Path,default=ROOT/"assets/profile/constellation.gif")
    args=ap.parse_args()
    data=json.loads(args.snapshot.read_text()) if args.snapshot else fetch()
    render(data,args.output)
    print(f"Generated constellation from {len(data['activity'])} days and {data['contributions']} contributions.")
