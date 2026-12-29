"""Generate crisp GitHub-safe SVG cards and a grid-bound copper leviathan GIF."""
from __future__ import annotations
import argparse
import datetime as dt
import json
import math
import os
import random
from collections import deque
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.sax.saxutils import escape
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from calendar_parser import CalendarParser

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/profile"
FONTDIR = ROOT / "scripts/fonts"
USER = "anshhgottacode"
FEATURED = ("legacy-java-modernizer", "change-detection-app")
BG, PANEL, BORDER, TEXT, MUTED = "#0d1019", "#111824", "#303a49", "#e3eaf5", "#b7c3d2"
BLUE, GOLD, JADE = "#91b5d9", "#dcb181", "#99c9b9"
COLORS = ["#142637", "#284c62", "#427d87", "#72b4ae", "#b4dfcc"]
LANG = {"Java":"#d3a477","CSS":"#8595d6","Python":"#72b5d3","JavaScript":"#e2c77e","HTML":"#cf9287","SCSS":"#cf9cc0","Dockerfile":"#75b5ab"}
FONTS = {}
for role,name in {"sans":"DejaVuSans.ttf","bold":"DejaVuSans-Bold.ttf","mono":"DejaVuSansMono.ttf","pixel":"horizon-pixel.ttf"}.items():
    font = TTFont(FONTDIR / name)
    FONTS[role] = (font, font.getGlyphSet(), font.getBestCmap(), font["head"].unitsPerEm)

def get(url, api=False):
    headers = {"User-Agent":"ansh-profile/2.0","Accept-Language":"en-US,en;q=0.9"}
    if api:
        headers.update({"Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28"})
        if os.getenv("GITHUB_TOKEN"): headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    with urlopen(Request(url,headers=headers),timeout=35) as response:
        data = response.read().decode("utf-8")
    return json.loads(data) if api else data

def fetch():
    parser=CalendarParser()
    parser.feed(get(f"https://github.com/users/{USER}/contributions"))
    activity=parser.activity()
    if not 350<=len(activity)<=380 or len({a[0] for a in activity})!=len(activity):
        raise ValueError("Unexpected GitHub calendar; preserving existing assets.")
    base="https://api.github.com"
    user=get(f"{base}/users/{USER}",True)
    repos=[]
    for page in range(1,11):
        batch=get(f"{base}/users/{USER}/repos?per_page=100&page={page}",True)
        repos.extend(batch)
        if len(batch)<100: break
    def search(kind,query):
        result=get(f"{base}/search/{kind}?"+urlencode({"q":query,"per_page":1}),True)
        if result.get("incomplete_results"): raise ValueError("Incomplete GitHub search results")
        return int(result["total_count"])
    counts={}
    for name in FEATURED:
        for k,v in get(f"{base}/repos/{USER}/{name}/languages",True).items():
            counts[k]=counts.get(k,0)+int(v)
    return {"activity":activity,"contributions":sum(r[1] for r in activity),
            "repos":user["public_repos"],"followers":user["followers"],
            "stars":sum(r["stargazers_count"] for r in repos if not r["fork"]),
            "projects":repos,
            "stats":{"commits":search("commits",f"author:{USER}"),
                     "prs":search("issues",f"author:{USER} type:pr"),
                     "issues":search("issues",f"author:{USER} type:issue")},
            "languages":[{"name":k,"bytes":v} for k,v in sorted(counts.items(),key=lambda p:-p[1])]}

# All labels are outlined using real font glyphs. No browser font fetching or rasterized text.
def type_size(size,role):
    return size if role=="pixel" else round(size*.80,2)

def width(text,size,role):
    size=type_size(size,role)
    font,_,cmap,upem=FONTS[role]
    return sum(font["hmtx"][cmap.get(ord(c),".notdef")][0] for c in text)*size/upem

def label(x,y,t,size=17,fill=TEXT,role="sans",align="left"):
    t=str(t)
    font,gs,cmap,upem=FONTS[role]
    scale=type_size(size,role)/upem
    if align=="right": x-=width(t,size,role)
    if align=="center": x-=width(t,size,role)/2
    paths=[]
    offset=0
    for char in t:
        name=cmap.get(ord(char),".notdef")
        pen=SVGPathPen(gs);gs[name].draw(pen)
        d=pen.getCommands()
        if d: paths.append(f'<path d="{d}" transform="translate({offset} 0)"/>')
        offset+=font["hmtx"][name][0]
    return f'<g fill="{fill}" transform="translate({x:.2f} {y:.2f}) scale({scale:.6f} {-scale:.6f})" aria-label="{escape(t, {chr(34): "&quot;"})}">{"".join(paths)}</g>'

def rect(x,y,w,h,fill,stroke=None,rx=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}"'+(f' stroke="{stroke}"' if stroke else '')+'/>'
def line(x1,y1,x2,y2,col=BORDER):
    return f'<path d="M{x1} {y1}H{x2}" stroke="{col}" fill="none"/>' if y1==y2 else f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{col}" fill="none"/>'

def stars(w,h,seed):
    rng=random.Random(seed)
    return "".join(rect(rng.randrange(8,w-8),rng.randrange(3,h-3),rng.choice([1,2]),1,rng.choice(["#202d3e","#253246","#1a2331"])) for _ in range(max(2,w*h//10000)))
def svg(name,w,h,parts,title,base=BG):
    body=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img"><title>{escape(title)}</title>{rect(0,0,w,h,base)}{stars(w,h,sum(map(ord,name)))}'+''.join(parts)+'</svg>'
    (ASSETS/name).write_text(body,encoding="utf-8")
def heading(y,text,col):
    return [rect(34,y-8,8,8,"#263640"),rect(31,y-11,8,8,col),label(51,y,text,22,TEXT,"bold")]

def identity():
    # Re-express the existing user-provided pixel avatar as vector rectangles, preserving the palette.
    avatar=Image.open(ROOT/"scripts/avatar.png").convert("RGB").resize((40,40),Image.Resampling.NEAREST)
    p=[rect(0,0,960,110,"#111b2a"),stars(960,110,123),rect(29,15,88,88,"#192737","#617b94"),rect(33,19,80,80,"#101720")]
    for y in range(40):
        x=0
        while x<40:
            c=avatar.getpixel((x,y));end=x+1
            while end<40 and avatar.getpixel((end,y))==c:end+=1
            p.append(rect(33+x*2,19+y*2,(end-x)*2,2,"#%02x%02x%02x"%c));x=end
    p.extend([rect(26,12,13,3,"#c2d2e4"),rect(26,12,3,13,"#c2d2e4"),rect(107,103,13,3,"#c2d2e4"),rect(117,93,3,13,"#c2d2e4"),
              label(139,32,"~/ anshhgottacode",15,BLUE,"mono"),label(139,69,"ANSH KUMAR SINGH",37,TEXT,"pixel"),label(139,94,"Computer Science & Engineering",17,MUTED,"mono"),
              label(31,145,"Building, debugging and learning in public.",19,TEXT)])
    first="Currently exploring ";second="backend development";third=" with "
    x=31
    for t,col in [(first,MUTED),(second,BLUE),(third,MUTED),("Spring Boot.",JADE)]:
        p.append(label(x,174,t,18,col));x+=width(t,18,"sans")
    svg("identity.svg",960,192,p,"Ansh Kumar Singh — Computer Science & Engineering")
    svg("linkedin.svg",144,46,[label(31,27,"LinkedIn",16,GOLD,"mono"),line(31,30,round(31+width("LinkedIn",16,"mono")),30,GOLD)],"LinkedIn")
    svg("email.svg",816,46,[label(12,27,"Email",16,GOLD,"mono"),line(12,30,round(12+width("Email",16,"mono")),30,GOLD)],"Email")
    p=[line(30,0,930,0)]+heading(40,"Tech stack",BLUE)
    x=31
    for t in ["Java","Spring Boot","React","MySQL","Maven","Git","GitHub","AI / LLM APIs"]:
        w=round(width(t,16,"mono")+20);p.extend([rect(x,57,w,30,"#141c29","#384455",2),label(x+10,78,t,16,"#ced8e5","mono")]);x+=w+8
    svg("tech.svg",960,110,p,"Tech stack — Java, Spring Boot, React, MySQL, Maven, Git, GitHub, AI / LLM APIs")
    svg("projects.svg",960,63,[line(30,0,930,0),*heading(40,"Projects",GOLD),label(930,40,"All repositories",15,MUTED,"mono","right")],"Projects — all repositories")
    for name,description,language,col in [
      ("legacy-java-modernizer","Multi-module Java project for modernizing legacy applications.","Java",GOLD),
      ("change-detection-app","Image comparison using pixel-wise differences, SSIM and FastAPI.","Python",BLUE)]:
        p=[rect(34,17,16,16,"#2d3542"),rect(30,13,16,16,col),label(57,29,name,20,TEXT,"bold"),label(57,55,description,17,MUTED),label(930,28,language,15,MUTED,"mono","right"),line(30,76,930,76)]
        svg(name+".svg",960,77,p,name+" — "+description)

def stats(data):
    p=[*heading(42,"GitHub statistics",BLUE),label(930,42,"Public GitHub data",15,MUTED,"mono","right")]
    p.extend([rect(30,61,444,263,PANEL,BORDER),rect(486,61,444,263,PANEL,BORDER),label(49,93,"Overview",21,TEXT,"bold"),label(505,93,"Programming languages",21,TEXT,"bold")])
    values=[("Total stars",data["stars"],GOLD),("Indexed commits",data["stats"]["commits"],BLUE),("Pull requests",data["stats"]["prs"],JADE),("Issues opened",data["stats"]["issues"],"#d29b94"),("Public repositories",data["repos"],"#c5b3d8")]
    for i,(name,n,col) in enumerate(values):
        y=126+i*32
        p.extend([rect(50,y-11,8,8,col),label(69,y,name,15,MUTED,"mono"),label(318,y,f"{n:,}",17,TEXT,"bold","right")])
    p.append('<circle cx="398" cy="191" r="47" fill="#101722" stroke="#47708a"/><circle cx="398" cy="191" r="40" fill="none" stroke="#30485e" stroke-dasharray="3 3"/><ellipse cx="398" cy="191" rx="52" ry="36" transform="rotate(-35 398 191)" stroke="#6e9bb8" fill="none"/>')
    p.extend([rect(354,157,6,6,GOLD),label(398,195,str(data["contributions"]),28,TEXT,"bold","center"),label(398,213,"contributions",10,MUTED,"mono","center"),label(398,255,"Past year",12,MUTED,"mono","center"),label(49,310,"Public counts · commits indexed by GitHub search",12,MUTED,"mono")])
    p.append(label(505,116,"Featured repositories · code bytes",13,MUTED,"mono"))
    langs=data["languages"];total=sum(i["bytes"] for i in langs)
    # Limit legend to six leading entries plus other languages if necessary.
    if len(langs)>7: langs=langs[:6]+[{"name":"Other","bytes":sum(i["bytes"] for i in langs[6:])}]
    x=505
    for l in langs:
        w=405*l["bytes"]/max(1,total)
        p.append(rect(round(x,2),132,round(w,2),11,LANG.get(l["name"],"#819aaf")));x+=w
    for i,l in enumerate(langs):
        x=505+(i%2)*207;y=172+(i//2)*29
        pct=100*l["bytes"]/max(1,total)
        p.extend([rect(x,y-11,10,10,LANG.get(l["name"],"#819aaf")),label(x+17,y,l["name"],14,TEXT,"mono"),label(x+194,y,"<0.1%" if pct<.1 else f"{pct:.1f}%",13,MUTED,"mono","right")])
    p.append(label(505,310,"Legacy Java Modernizer + Change Detection",12,MUTED,"mono"))
    svg("statistics.svg",960,344,p,"GitHub statistics and programming language distribution")

DIRS=((1,0),(0,1),(-1,0),(0,-1))
def route_for(board):
    route=[(x,3) for x in range(8) if (x,3) in board]
    if not route: route=[next(iter(board))]
    def go(goal):
        if goal not in board or goal==route[-1]:return
        start=route[-1];blocked=set(route[-10:-1])
        for avoid in (True,False):
            q=deque([start]);parent={start:None}
            while q:
                p=q.popleft()
                if p==goal:break
                for dx,dy in sorted(DIRS,key=lambda d:abs(p[0]+d[0]-goal[0])+abs(p[1]+d[1]-goal[1])):
                    n=(p[0]+dx,p[1]+dy)
                    if n in board and n not in parent and (not avoid or n not in blocked or n==goal):
                        parent[n]=p;q.append(n)
            if goal in parent:
                steps=[];cur=goal
                while cur!=start:steps.append(cur);cur=parent[cur]
                route.extend(reversed(steps));return
    for target,(_,count,_) in sorted(board.items()):
        if not count or target in route:continue
        while target[0]-route[-1][0]>9:
            x,y=route[-1];go((x+6,5 if y<3 else 1))
            if route[-1]==(x,y):break
        go(target)
    if route[-1][0]<max(x for x,y in board)-2:
        go((max(x for x,y in board)-1,3))
    return route

def sprite(role,orient,shade):
    im=Image.new("RGB",(12,12),"#704126")
    d=ImageDraw.Draw(im)
    def r(x,y,w,h,c):d.rectangle((x,y,x+w-1,y+h-1),fill=c)
    if role in ("head","bite"):
        r(1,2,8,8,"#57301f");r(2,1,5,10,"#57301f");r(6,3,5,6,"#874a2b")
        r(2,3,7,6,"#bd7743");r(2,2,5,2,"#dba36e");r(3,8,5,2,"#95512b")
        r(1,1,2,2,"#b77b4a");r(1,9,2,2,"#b77b4a");r(7,4,2,2,"#ffe2ad");r(8,4,1,2,"#342013")
        r(9,6,2,1,"#402518");r(6,7,5,1,"#57301f");r(4,4,2,1,"#d59b63")
        if role=="bite":r(9,7,2,2,"#211610");r(9,7,1,1,"#e7c49b")
    elif role=="tail":
        r(4,4,7,4,"#653821");r(7,3,4,6,"#653821");r(5,5,6,2,"#a76137");r(9,4,2,4,"#c08750")
    else:
        r(1,0,10,12,"#693a23");r(0,2,12,8,"#693a23");c="#a15b32" if shade else "#b96e3b"
        r(2,1,8,10,c);r(1,3,10,6,c);r(3,2,5,2,"#cf9158");r(3,8,5,2,"#764522");r(5,4,2,3,"#b77a45")
    return im.rotate(-90*orient,Image.Resampling.NEAREST)

def animation(data):
    rows=sorted(data["activity"])
    start=dt.date.fromisoformat(rows[0][0]);end=dt.date.fromisoformat(rows[-1][0])
    # Anchor to Sunday so partial starting weeks remain correctly aligned.
    sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    board={}
    for date,count,level in rows:
        day=dt.date.fromisoformat(date);n=(day-sunday).days
        board[n//7,n%7]=(day,count,level)
    weeks=max(i[0] for i in board)+1
    if not 50<=weeks<=55: raise ValueError("Unexpected calendar width")
    # Text header and month labels are vectors; only the feeding counter and ocean animate.
    step=16 if weeks>53 else 17;left=(960-((weeks-1)*step+14))//2
    p=[line(30,0,930,0),*heading(41,"Activity",JADE),label(930,41,"GitHub profile",15,MUTED,"mono","right"),
       label(31,79,str(data["contributions"]),25,TEXT,"bold"),label(31+width(str(data["contributions"]),25,"bold")+10,79,"contributions",18,MUTED)]
    prev=None
    for (x,y),(day,_,__) in sorted(board.items()):
        if day.month!=prev:
            prev=day.month
            if day.day<=7 and x<weeks-1:p.append(label(left+x*step,110,day.strftime("%b"),12,MUTED,"mono"))
    svg("activity-heading.svg",960,119,p,"Activity — GitHub contribution calendar")
    p=[label(31,24,f"{start:%b %Y} – {end:%b %Y} · GitHub snapshot {end:%d %b %Y}",13,MUTED,"mono"),label(774,24,"Less",13,MUTED,"mono")]
    for i,c in enumerate(COLORS):p.append(rect(815+i*14,12,11,11,c,rx=1))
    p.append(label(930,24,"More",13,MUTED,"mono","right"))
    svg("activity-footer.svg",960,40,p,"Calendar dates and contribution intensity legend")
    scale=2;W,H=960*scale,161*scale;top=36;size=14
    base=Image.new("RGB",(W,H),BG);d=ImageDraw.Draw(base)
    d.rectangle((left*scale,(top-6)*scale,(left+(weeks-1)*step+size)*scale-1,(top+7*step)*scale),fill="#0a1421")
    def tile(pos,col,draw):
        x,y=pos;px=(left+x*step)*scale;py=(top+y*step)*scale
        draw.rounded_rectangle((px,py,px+size*scale-1,py+size*scale-1),radius=2*scale,fill=col)
    for pos,(_,count,level) in board.items():
        x,y=pos;wave=math.sin(x*.45+y*.8)*.5+math.sin(x*.23-y*1.5)*.5
        depth=round(25+y*1.5+wave*5);water=(round(10+wave*3)+3,depth+5,depth+16)
        tile(pos,COLORS[max(0,min(4,level))] if count else water,d)
        if not count and (x*29+y*13)%47==0:
            px=(left+x*step+3)*scale;py=(top+y*step+3)*scale
            d.rectangle((px,py,px+4*scale-1,py+scale-1),fill="#34566a")
    fallback=[rect(left,top-6,(weeks-1)*step+size,7*step+6,"#0a1421")]
    for (x,y),(_,count,level) in board.items():
        wave=math.sin(x*.45+y*.8)*.5+math.sin(x*.23-y*1.5)*.5
        depth=round(25+y*1.5+wave*5);water="#%02x%02x%02x"%(round(10+wave*3)+3,depth+5,depth+16)
        fallback.append(rect(left+x*step,top+y*step,size,size,COLORS[max(0,min(4,level))] if count else water,rx=2))
    svg("contribution-static.svg",960,161,fallback,"Static cosmic ocean contribution graph")
    route=route_for(board);fed=set();number=0;frames=[];durations=[]
    font=ImageFont.truetype(str(FONTDIR/"DejaVuSansMono.ttf"),12*scale)
    bold=ImageFont.truetype(str(FONTDIR/"DejaVuSans-Bold.ttf"),15*scale)
    sprites={}
    palette=None
    def direction(a,b):
        diff=(b[0]-a[0],b[1]-a[1]);return DIRS.index(diff) if diff in DIRS else 0
    for i,pos in enumerate(route):
        bite=board[pos][1]>0 and pos not in fed
        if bite:fed.add(pos);number+=board[pos][1]
        frame=base.copy();dr=ImageDraw.Draw(frame)
        for p2 in fed:tile(p2,"#142a3c",dr)
        body=route[max(0,i-9):i+1]
        for j,part in enumerate(body):
            role=("bite" if bite else "head") if j==len(body)-1 else "tail" if j==0 else "body"
            orient=direction(body[j-1],part) if j else direction(part,body[1]) if len(body)>1 else 0
            key=(role,orient,j%2)
            if key not in sprites:sprites[key]=sprite(*key).resize((size*scale,size*scale),Image.Resampling.NEAREST)
            px=(left+part[0]*step)*scale;py=(top+part[1]*step)*scale
            frame.paste(sprites[key],(px,py))
        dr.text((31*scale,6*scale),str(number),font=bold,fill=JADE)
        dr.text((31*scale+dr.textlength(str(number),font=bold)+11*scale,8*scale),("contribution devoured" if number==1 else "contributions devoured"),font=font,fill=MUTED)
        if palette is None:
            # One shared palette means unchanged pixels can be encoded as GIF frame deltas.
            sample=Image.new("RGB",(W,H+12),BG)
            sample.paste(frame,(0,0))
            for k,role in enumerate(("head","bite","body","tail")):
                sample.paste(sprite(role,0,k%2),(k*12,H))
            palette=sample.quantize(colors=128,dither=Image.Dither.NONE)
        frames.append(frame.quantize(palette=palette,dither=Image.Dither.NONE));durations.append(140)
    assert number==sum(n for _,n,_ in board.values()),(number,data["contributions"])
    durations[-1]=1500
    path=ASSETS/"contribution-ocean.gif";temp=path.with_suffix(".tmp.gif")
    frames[0].save(temp,save_all=True,append_images=frames[1:],duration=durations,loop=0,optimize=True,disposal=1)
    with Image.open(temp) as im:
        assert im.size==(W,H) and im.n_frames>1
    temp.replace(path)
    print(f"Rendered {len(frames)} animation frames; all {number} contributions consumed.")

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--snapshot",type=Path,help="Use saved public snapshot without network.")
    args=ap.parse_args()
    data=json.loads(args.snapshot.read_text()) if args.snapshot else fetch()
    ASSETS.mkdir(parents=True,exist_ok=True)
    identity();stats(data);animation(data)
if __name__=="__main__":main()
