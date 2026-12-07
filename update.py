from sources.psa_matches import parse_draw
from core.reconcile import preserve_time, recent_unresolved
import json, re, hashlib, logging, os, sys
from core.policy import normalize, knockout as is_knockout, due, interval, LIMITATIONS
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
from icalendar import Calendar, Event
ROOT=Path(__file__).resolve().parent
CFG=json.loads((ROOT/'config.json').read_text())
OUT=ROOT/'public'; OUT.mkdir(exist_ok=True)
NOW=datetime.now(timezone.utc); TODAY=NOW.date()
BASE='https://site.api.espn.com/apis/site/v2/sports/'
PSA='https://www.psasquashtour.com/tournaments/'
MAR='https://en.run-motion.com/world-marathon-majors/'
UFC='https://www.ufcschedule.org/calendar/ufc.ics'
S=requests.Session(); S.headers['User-Agent']='Mozilla/5.0'
S.mount('https://',HTTPAdapter(max_retries=Retry(total=1,backoff_factor=1,status_forcelist=[429,500,502,503,504],respect_retry_after_header=False)))
logging.basicConfig(level=logging.INFO)
def get(url,**params):
 r=S.get(url,params=params,timeout=(5,15)); r.raise_for_status(); return r

def norm(s): return normalize(s)
def matches(name, choices): return any(norm(x) in norm(name) for x in choices)
def dt(s):
 d=datetime.fromisoformat(s.replace('Z','+00:00'))
 if d.tzinfo is None: raise ValueError('Timezone missing')
 return d.astimezone(timezone.utc)
def event(key,title,start,end=None,notes='',location=''):
 e=Event(); e.add('uid',hashlib.sha256(key.encode()).hexdigest()+'@personal-sports'); e.add('summary',title); e.add('dtstart',start); e.add('dtend',end or start+timedelta(hours=2) if isinstance(start,datetime) else end or start+timedelta(days=1)); e.add('dtstamp',NOW)
 if notes:e.add('description',notes)
 if location:e.add('location',location)
 return e

def scoreboard(path, days=120, chunk=14):
    if path.startswith("tennis/"):
        queries = [
            f"{TODAY + timedelta(days=i):%Y%m%d}"
            for i in range(-2, min(days, 21) + 1)
        ]
    else:
        queries = [
            f"{TODAY + timedelta(days=i):%Y%m%d}"
            for i in range(-7, min(days, 45) + 1)
        ]

    for query in queries:
        data = get(
            BASE + path + "/scoreboard",
            dates=query
        ).json()

        events = data.get("events")

        if not isinstance(events, list):
            raise ValueError(f"Invalid ESPN response: {path} {query}")

        yield from events


def team_schedule(path, team_id):
    data = get(
        BASE + path + "/teams/" + str(team_id) + "/schedule"
    ).json()

    events = data.get("events")

    if not isinstance(events, list) or not events:
        raise ValueError("Invalid or empty team schedule")

    return events

def team_names(c):
    competitors = [
        x for x in c.get("competitors", [])
        if "team" in x
    ]

    competitors.sort(
        key=lambda x: 0 if x.get("homeAway") == "home" else 1
    )

    return [
        x["team"]["displayName"]
        for x in competitors
    ]

def games(path, kind):
    items = (
        team_schedule("basketball/nba", 24)
        if kind == "spurs"
        else scoreboard(path, days=21 if kind == "messi" else 45)
    )

    for item in items:
        for c in item.get("competitions", []):
            names = team_names(c)

            if len(names) != 2:
                continue

            status = c.get("status", {}).get("type", {}).get("name", "")

            if status in ("STATUS_CANCELED", "STATUS_POSTPONED"):
                continue

            stage = " ".join([
                " ".join(
                    str(x.get("headline", ""))
                    for x in c.get("notes", [])
                ),
                str(c.get("series", {}).get("title", "")),
                str(c.get("type", {}).get("text", ""))
            ])

            if kind == "laliga":
                if not any(matches(n, ["Barcelona", "Real Madrid"]) for n in names):
                    continue

            if kind == "epl":
                if not any(matches(n, CFG["epl"]) for n in names):
                    continue

            if kind == "ucl":
                major = any(matches(n, CFG["ucl"]) for n in names)
                knockout = is_knockout(stage)
                if not (major or knockout):
                    continue

            if kind == "spurs":
                if not any(matches(n, ["San Antonio Spurs"]) for n in names):
                    continue

            if kind == "messi":
                if not any(
                    norm(n) in [norm(CFG["messi_club"]), norm("Argentina")]
                    for n in names
                ):
                    continue

            start = dt(c.get("date") or item["date"])

            if start.date() < TODAY - timedelta(days=7):
                continue

            key = "espn:" + str(c.get("id") or item["id"])

            if c.get("timeValid", item.get("timeValid")) is False:
                start = start.date()

            yield event(
                key,
                " vs ".join(names) + (" — Kickoff TBC" if not isinstance(start, datetime) else ""),
                start,
                end=start + timedelta(hours=2.5) if kind == "spurs" and isinstance(start, datetime) else None,
                notes="Messi participation not guaranteed." if kind == "messi" else "Estimated duration; start time from source." if kind == "spurs" else "",
                location=c.get("venue", {}).get("fullName", "")
            )

def messi():
    errors = []
    rows = []

    for league in CFG["messi_leagues"]:
        try:
            rows.extend(
                games("soccer/" + league, "messi")
            )
        except Exception as exc:
            errors.append(f"{league}: {exc}")

    if errors:
        raise RuntimeError(
            "Incomplete Messi coverage: " + "; ".join(errors)
        )

    # An empty schedule can be legitimate.
    return rows


def tennis():
    for t in scoreboard("tennis/atp", days=21):
        name = t.get("name", "")

        if not matches(name, CFG["tennis"]):
            continue

        for g in t.get("groupings", []):
            grouping = g.get("grouping", {})

            if grouping.get("slug") != "mens-singles":
                continue

            for c in g.get("competitions", []):
                rd = c.get("round", {}).get("displayName", "")

                if not (
                    rd.lower() in ("quarterfinal", "semifinal", "final")
                    or matches(name, ["ATP Finals"])
                ):
                    continue

                if c.get("status", {}).get("type", {}).get("name") in (
                    "STATUS_CANCELED", "STATUS_POSTPONED"
                ):
                    continue

                players = [
                    x.get("athlete", {}).get("displayName", "")
                    for x in c.get("competitors", [])
                ]

                if len(players) != 2 or not all(players):
                    continue

                start = dt(c.get("date") or c["startDate"])

                if not (
                    TODAY - timedelta(days=7)
                    <= start.date()
                    <= TODAY + timedelta(days=21)
                ):
                    continue

                if c.get("timeValid") is False:
                    start = start.date()

                yield event(
                    "tennis:" + str(c["id"]),
                    f"{name}: {rd} - " + " vs ".join(players),
                    start
                )

def ufc():
 cal=Calendar.from_ical(get(UFC).content)
 for e in cal.walk('VEVENT'):
  title=str(e.get('summary',''))
  if not re.search(r'\bUFC\b',title,re.I):continue
  # Only accept titles without explicit results; discard all upstream notes/URLs.
  if re.search(r'\b(wins?|defeats?|winner|knockout|submission|decision)\b',title,re.I):continue
  start=e.decoded('dtstart'); end=e.decoded('dtend') if 'dtend' in e else None
  if isinstance(start,datetime) and start.tzinfo: start=start.astimezone(timezone.utc)
  if isinstance(end,datetime) and end.tzinfo: end=end.astimezone(timezone.utc)
  if isinstance(start,datetime) and start.tzinfo is None:raise ValueError('Floating UFC time')
  if isinstance(start,datetime) and start < NOW-timedelta(days=7):continue
  if isinstance(start,datetime) and 'main card' in title.lower():end=start+timedelta(hours=3)
  yield event('ufc:'+str(e['uid']),title,start,end,notes='Estimated end time; full bout list unavailable.')

def squash_tournaments():
 soup=BeautifulSoup(get(PSA).text,'html.parser'); found=0
 for tr in soup.select('tr'):
  cells=tr.find_all('td'); text=tr.get_text(' ',strip=True)
  if len(cells)<3:continue
  # Level may be represented by an image alt/title rather than visible text.
  levels=' '.join(str(x.get('alt',''))+' '+str(x.get('title','')) for x in tr.select('img,[title]'))+' '+ ' '.join(x.get_text(' ',strip=True) for x in cells[3:])
  name=cells[1].get_text(' ',strip=True)
  if not any(re.search(r'\b'+re.escape(k)+r'\b',levels+' '+name,re.I) for k in CFG['psa_tiers']):continue
  m=re.search(r'([A-Za-z]{3})\s+(\d{1,2})\s*[-–]\s*([A-Za-z]{3})\s+(\d{1,2})',cells[0].get_text(' ',strip=True))
  y=re.search(r'\b(20\d{2})\b',name)
  if not m or not y:continue
  a,d,b,f=m.groups(); year=int(y[1]); start=datetime.strptime(f'{year} {a} {d}','%Y %b %d').date(); end=datetime.strptime(f'{year} {b} {f}','%Y %b %d').date()
  if end<start:end=end.replace(year=year+1)
  if end<TODAY-timedelta(days=7):continue
  link=cells[1].find('a',href=True); key=urljoin(PSA,link['href']) if link else name
  found+=1; yield (key,name,start,end,cells[2].get_text(' ',strip=True))
 if not found:raise ValueError('No identifiable PSA tournament rows; inspect source markup')

def squash():
    tournaments=list(squash_tournaments())
    windows=[(datetime.combine(a,datetime.min.time(),timezone.utc)-timedelta(hours=14),datetime.combine(b+timedelta(days=1),datetime.min.time(),timezone.utc)+timedelta(hours=12)) for _,_,a,b,_ in tournaments]
    rows=[]
    for url,name,a,b,location in tournaments:
        if a>TODAY+timedelta(days=7): continue
        if not url.startswith(PSA.split('/tournaments/')[0]+'/tournament/'): continue
        for key,title,start,end,notes,loc in parse_draw(get(url).text,url,name,location,TODAY):
            rows.append(event(key,title,start,end,notes=notes,location=loc))
    tmp=OUT/'squash_windows.tmp'
    tmp.write_text(json.dumps([[a.isoformat(),b.isoformat()] for a,b in windows]))
    tmp.replace(OUT/'squash_windows.json')
    return rows

def marathons():
 soup=BeautifulSoup(get(MAR).text,'html.parser'); found=set()
 for tr in soup.select('tr'):
  cells=tr.find_all(['td','th']); text=tr.get_text(' ',strip=True)
  if len(cells)<2:continue
  for city in ['Tokyo','Boston','London','Cape Town','Sydney','Berlin','Chicago','New York','Shanghai']:
   if not re.search(r'\b'+city+r'\b',cells[0].get_text(' ',strip=True),re.I):continue
   m=re.search(r'\b(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\b',text,re.I)
   year=re.search(r'20\d{2}',soup.title.get_text() if soup.title else '')
   if not m or not year:continue
   start=datetime.strptime(f'{m[1]} {m[2]} {year[0]}','%d %B %Y').date(); end=start+timedelta(days=1)
   if city=='London' and re.search(r'24\s*(?:and|&|–|-)\s*25',text):start=start.replace(day=24);end=start+timedelta(days=2)
   if start<TODAY-timedelta(days=7):continue
   found.add(city);yield event(f'marathon:{city}:{start.year}',city+' Marathon'+(' (candidate)' if city=='Shanghai' else ' - elite women' if city=='London' and start.year==2027 else ''),start,end,notes='Race date; elite start time not verified.')
 if not found:raise ValueError('No marathon dates parsed')

SOURCES={'laliga':lambda:games('soccer/esp.1','laliga'),'epl':lambda:games('soccer/eng.1','epl'),'ucl':lambda:games('soccer/uefa.champions','ucl'),'spurs':lambda:games('basketball/nba','spurs'),'messi':messi,'ufc':ufc,'squash':squash,'marathons':marathons}
def publish(name,rows):
 path=OUT/(name+'.ics'); unique={str(e['uid']):e for e in rows}
 if not unique and path.exists() and name not in ('tennis','messi','ucl','squash'):raise ValueError('Unexpected empty feed; retaining previous copy')
 old={}
 if path.exists():old={str(e['uid']):e for e in Calendar.from_ical(path.read_bytes()).walk('VEVENT')}
 cal=Calendar();cal.add('prodid','-//Personal Sports Calendar//EN');cal.add('version','2.0');cal.add('x-wr-calname',name);cal.add('x-published-ttl','PT1H')
 for uid,e in sorted(unique.items()):
  prev=old.get(uid)
  if prev:
   e=preserve_time(prev,e)
   fields=['summary','dtstart','dtend','description','location']; same=all(str(prev.get(k))==str(e.get(k)) for k in fields)
   e.add('sequence',int(prev.get('sequence',0))+(not same))
   if same:e['dtstamp']=prev['dtstamp']
  else:e.add('sequence',0)
  cal.add_component(e)
 payload=cal.to_ical(); Calendar.from_ical(payload); tmp=path.with_suffix('.tmp');tmp.write_bytes(payload);tmp.replace(path)
 return len(unique)
def refresh_interval(name):
 if recent_unresolved(OUT/(name+'.ics'), NOW):
  return .5 if name in ('squash','ufc','spurs','messi') else 2
 if name=='squash':
  try:
   windows=[(datetime.fromisoformat(a),datetime.fromisoformat(b)) for a,b in json.loads((OUT/'squash_windows.json').read_text())]
   return interval(name,NOW,windows)
  except (OSError,ValueError): return .5

 path=OUT/(name+'.ics')
 windows=[]
 try:
  for e in Calendar.from_ical(path.read_bytes()).walk('VEVENT'):
   a=e.decoded('dtstart'); b=e.decoded('dtend')
   if not isinstance(a,datetime):
    a=datetime.combine(a,datetime.min.time(),timezone.utc)-timedelta(hours=14)
    b=datetime.combine(b,datetime.min.time(),timezone.utc)+timedelta(hours=12)
   if a.tzinfo and b.tzinfo:windows.append((a,b))
 except (OSError,ValueError,KeyError):pass
 return interval(name,NOW,windows)

def main():
 import argparse
 parser=argparse.ArgumentParser()
 parser.add_argument('--force',action='store_true')
 parser.add_argument('--source',choices=list(SOURCES),action='append')
 args=parser.parse_args()
 status=OUT/'status.json'
 try: report=json.loads(status.read_text()).get('sources',{})
 except (OSError,ValueError): report={}
 failed=False
 for name,source in SOURCES.items():
  if name=='tennis':continue
  if args.source and name not in args.source:continue
  previous=report.get(name,{})
  if not args.force and not args.source and (OUT/(name+'.ics')).exists() and due(previous.get('last_attempt',previous.get('last_success')),NOW,refresh_interval(name)) is False:continue
  print('Updating '+name,flush=True)
  try:
   rows=list(source()); count=publish(name,rows)
   report[name]={'count':count,'ok':True,'coverage':'partial' if count else 'empty_unverified','limitations':LIMITATIONS[name],'unresolved_times':sum(not isinstance(e.decoded('dtstart'),datetime) for e in Calendar.from_ical((OUT/(name+'.ics')).read_bytes()).walk('VEVENT')),'last_success':NOW.isoformat(),'last_attempt':NOW.isoformat()}
   print(f'{name}: {count} events',flush=True)
  except Exception as exc:
   logging.exception(name);report[name]={**previous,'ok':False,'error':str(exc),'last_attempt':NOW.isoformat(),'coverage':'stale','limitations':LIMITATIONS[name]};failed=True
  tmp=status.with_suffix('.tmp');tmp.write_text(json.dumps({'checked':NOW.isoformat(),'sources':report},indent=2));tmp.replace(status)
 return int(failed)
if __name__=='__main__':sys.exit(main())
