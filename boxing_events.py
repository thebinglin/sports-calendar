"""Conservative two-schedule boxing discovery; no results or odds exported."""
import re, hashlib, unicodedata
from datetime import datetime, timedelta
from urllib.request import urlopen, Request
from bs4 import BeautifulSoup
SCENE='https://www.boxingscene.com/schedule'
WBN='https://www.worldboxingnews.com/upcoming-boxing-schedule/'
# Mainstream crossover headliners; other fights require explicit matchup approval.
ELITE={'tysonfury','anthonyjoshua','oleksandrusyk','deontaywilder','caneloalvarez','saulalvarez','terencecrawford','naoyainoue','gervontadavis'}
EXCEPTIONS={frozenset(x) for x in [('dmitrybivol','arturbeterbiev'),('naoyainoue','juntonakatani'),('caneloalvarez','davidbenavidez'),('oleksandrusyk','danieldubois')]}
def norm(s): return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def pair(a,b): return frozenset((norm(a),norm(b)))
def eligible(a,b):
    p=pair(a,b); return len(p)==2 and (p<=ELITE or p in EXCEPTIONS)
def text(html): return ' '.join(BeautifulSoup(html,'html.parser').stripped_strings)
def get(url):
    with urlopen(Request(url,headers={'User-Agent':'PersonalSportsCalendar/1.0'}),timeout=20) as r: return text(r.read())
MONTH=r'Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec'
NAME=r"[\wÀ-ž’' .-]{2,70}"
def parse_scene(s):
    # Anchor on upcoming card date, not undercard listings or results.
    s=re.split(r'Upcoming fights',s,flags=re.I,maxsplit=1)[-1]
    out=[]
    for m in re.finditer(r'('+NAME+r')\s+vs\.?\s+('+NAME+r')\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun),\s+('+MONTH+r')\s+(\d{1,2}),\s+(20\d{2})',s,re.I):
        a,b,mo,d,y=m.groups(); a=a.strip(); b=b.strip()
        # Recover exact elite names if surrounding navigation text was captured.
        words=a.split(); a=next((' '.join(words[i:]) for i in range(len(words)) if norm(' '.join(words[i:])) in ELITE or any(norm(' '.join(words[i:])) in p for p in EXCEPTIONS)),a)
        if not eligible(a,b): continue
        dt=datetime.strptime(f'{y} {mo} {d}','%Y %b %d').date()
        out.append((a,b,dt))
    return out

def corroborated(s,a,b,d):
    # WBN groups fights under month/year and day headings. Require same pair and day.
    months=list(re.finditer(r'\b('+MONTH+r')[a-z]*\s+(20\d{2})\b',s,re.I))
    for i,m in enumerate(months):
        if int(m[2])!=d.year or datetime.strptime(m[1].title(),'%b').month!=d.month: continue
        block=s[m.end():months[i+1].start() if i+1<len(months) else len(s)]
        days=list(re.finditer(r'\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s+('+MONTH+r')[a-z]*\s+(\d{1,2})\b',block,re.I))
        for j,x in enumerate(days):
            if int(x[2])!=d.day: continue
            part=block[x.end():days[j+1].start() if j+1<len(days) else len(block)]
            if re.search(r'cancelled|canceled|postponed',part,re.I): continue
            n=norm(part)
            if norm(a)+'vs'+norm(b) in n or norm(b)+'vs'+norm(a) in n: return True
    return False

def discover(today):
    s=get(SCENE); w=get(WBN); candidates=parse_scene(s)
    rows=[]
    for a,b,d in candidates:
        if not today-timedelta(days=1)<=d<=today+timedelta(days=180) or not corroborated(w,a,b,d): continue
        key='boxing:'+hashlib.sha256('|'.join(sorted(pair(a,b))).encode()).hexdigest()[:24]+':'+str(d.year)
        rows.append({'id':key,'title':f'{a} vs {b} — Boxing (Time TBC)','start':str(d),'teams':[a,b],'source':SCENE+'\n'+WBN,'note':'Listed on two published schedules; venue-local date. Exact start not verified.'})
    return rows
