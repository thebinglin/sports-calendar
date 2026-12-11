"""Conservative special-event feed; run from repository root."""
import json, re, hashlib, urllib.request, urllib.parse, unicodedata, os
from datetime import datetime, date, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
UTC=timezone.utc
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public'
BASE='https://site.api.espn.com/apis/site/v2/sports/'
LEAGUES={'soccer/fifa.world.u17':'FIFA U17 World Cup','soccer/fifa.world.u20':'FIFA U20 World Cup','soccer/fifa.world':'FIFA World Cup','soccer/fifa.wwc':'FIFA Women’s World Cup','basketball/nba':'NBA','soccer/eng.fa':'FA Cup','soccer/eng.league_cup':'English League Cup','soccer/esp.copa_del_rey':'Copa del Rey','soccer/esp.super_cup':'Spanish Super Cup','soccer/uefa.euro':'UEFA Euro','soccer/conmebol.america':'Copa América','soccer/fifa.cwc':'FIFA Club World Cup','basketball/fiba':'FIBA Basketball'}

def norm(s): return re.sub('[^a-z0-9]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())
def fetch(path, **params):
    url=BASE+path+'?'+urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'PersonalSportsCalendar/1.0','Accept':'application/json'}),timeout=12) as r: return json.load(r)
def parse_event(league,e):
    c=(e.get('competitions') or [{}])[0]
    stage=' '.join([str(x.get('headline','')) for x in c.get('notes',[])]+[str(c.get('series',{}).get('title','')),str(c.get('type',{}).get('text',''))])
    if league=='basketball/nba':
        if not (re.search(r'\b(?:nba )?finals\b',stage,re.I) and re.search(r'\bgame [1-7]\b',stage,re.I) or re.search(r'\bgame 7\b',stage,re.I) or re.search(r'nba cup.*(?:final|championship)|championship game',stage,re.I) and not re.search(r'semi|quarter',stage,re.I)): return None
        if re.search(r'if necessary|if needed|if required',stage,re.I): return None
    elif not re.search(r'\bfinal\b',stage,re.I) or re.search(r'semi|quarter|third.place|round of',stage,re.I): return None
    status=c.get('status',e.get('status',{})).get('type',{})
    if status.get('name') not in ('STATUS_SCHEDULED','STATUS_FINAL','STATUS_IN_PROGRESS','STATUS_HALFTIME'): return None
    names=[x.get('team',{}).get('displayName','') for x in c.get('competitors',[])]
    if len(names)!=2 or any(not n or re.search(r'\b(TBD|TBC|winner|loser)\b',n,re.I) for n in names): return None
    if league=='basketball/nba' and any('spurs' in n.lower() for n in names): return None
    if league.startswith('soccer/') and any(n.lower()=='argentina' for n in names) and league=='soccer/fifa.world': return None
    if c.get('date') is None or not e.get('id'): return None
    start=datetime.fromisoformat(c['date'].replace('Z','+00:00'))
    if start.tzinfo is None: return None
    if c.get('timeValid') is False or e.get('timeValid') is False: return None
    title=LEAGUES[league]+' — '+(('Game '+re.search(r'\bgame ([1-7])\b',stage,re.I)[1]+' — '+' vs '.join(names) if re.search(r'\bgame ([1-7])\b',stage,re.I) else 'Cup Final') if league=='basketball/nba' else 'Final')
    return {'id':league+':'+str(e['id']),'title':title,'start':start.astimezone(UTC).isoformat(),'teams':names,'source':'https://www.espn.com/','hours':3,'note':'Scheduled start; duration estimated.'}

def startval(s): return datetime.fromisoformat(s.replace('Z','+00:00')) if 'T' in s else date.fromisoformat(s)
def day(s):
    v=startval(s); return v.astimezone(ZoneInfo('Australia/Sydney')).date() if isinstance(v,datetime) else v

def dedup(rows,existing):
    out=[]
    for r in rows:
        if any(norm(r['title'])==norm(t) and abs((day(r['start'])-d).days)<=1 for t,d in existing): continue
        if any(len(r.get('teams',[]))==2 and all(norm(n) in norm(t) for n in r['teams']) and abs((day(r['start'])-d).days)<=1 for t,d in existing): continue
        if any(norm(r['title'])==norm(x['title']) and abs((day(r['start'])-day(x['start'])).days)<=1 for x in out): continue
        out.append(r)
    return out

def publish(rows):
    from icalendar import Calendar,Event
    p=OUT/'marquee-master.cache'; old={}
    if p.exists(): old={str(e['uid']):e for e in Calendar.from_ical(p.read_bytes()).walk('VEVENT')}
    cal=Calendar(); cal.add('version','2.0'); cal.add('prodid','-//Personal Sports Special Events//EN'); cal.add('x-wr-calname','Sports – Special Events'); cal.add('x-published-ttl','PT1H')
    for r in rows:
        e=Event(); uid=hashlib.sha256(r['id'].encode()).hexdigest()+'@special-sports'; a=startval(r['start']); e.add('uid',uid); e.add('summary',r['title']); e.add('x-marquee-teams','|'.join(r.get('teams',[]))); e.add('dtstart',a); e.add('dtend',a+timedelta(hours=r.get('hours',3)) if isinstance(a,datetime) else a+timedelta(days=1)); e.add('description',r.get('note','')+'\nSource: '+r['source']); e.add('dtstamp',datetime.now(UTC)); prev=old.get(uid); same=prev is not None and all(str(e.get(k))==str(prev.get(k)) for k in ('summary','dtstart','dtend','description')); e.add('sequence',int(prev.get('sequence',0))+(not same) if prev is not None else 0)
        if same: e['dtstamp']=prev['dtstamp']
        cal.add_component(e)
    tmp=p.with_suffix('.tmp'); tmp.write_bytes(cal.to_ical()); Calendar.from_ical(tmp.read_bytes()); tmp.replace(p)

def main():
    from icalendar import Calendar
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--offline',action='store_true'); ap.add_argument('--force',action='store_true'); args=ap.parse_args()
    OUT.mkdir(exist_ok=True); now=datetime.now(UTC); today=now.date(); state=OUT/'special-status.json'; cache=OUT/'special-cache.json'
    previous=json.loads(state.read_text()) if state.exists() else {}
    if (OUT/'marquee-master.cache').exists() and not args.offline and not args.force and previous.get('checked') and now-datetime.fromisoformat(previous['checked'])<timedelta(hours=23): return
    seeds=json.loads((ROOT/'special-confirmed.json').read_text()); rows=json.loads(cache.read_text()) if cache.exists() else []; byid={r['id']:r for r in rows}; errors=[]; successes=0
    if not args.offline:
        # Single-day queries avoid ESPN date-range failures. Scan near-term dates only.
        for league in LEAGUES:
            for offset in range(-2,8):
                d=today+timedelta(days=offset)
                try:
                    data=fetch(league+'/scoreboard',dates=d.strftime('%Y%m%d')); events=data['events']; assert isinstance(events,list)
                    for e in events:
                        key=league+':'+str(e.get('id')); c=(e.get('competitions') or [{}])[0]; status=c.get('status',e.get('status',{})).get('type',{}).get('name')
                        if status in ('STATUS_CANCELED','STATUS_POSTPONED'): byid.pop(key,None); continue
                        r=parse_event(league,e)
                        if r: byid[r['id']]=r
                    successes+=1
                except Exception as exc:
                    errors.append(league+' '+str(d)+': '+type(exc).__name__)
                    if isinstance(exc,urllib.error.URLError): break
    if not args.offline:
        try:
            from boxing_events import discover
            for r in discover(today):
                byid[r['id']]=r
            successes+=1
        except Exception as exc:
            errors.append('boxing: '+type(exc).__name__)
    from boxing_events import eligible
    def allowed(r):
        if not r['id'].startswith('boxing:'): return True
        teams=r.get('teams',[])
        return len(teams)==2 and eligible(*teams)
    rows=[r for r in byid.values() if allowed(r) and day(r['start'])>=today-timedelta(days=7)]
    existing=[]
    for p in OUT.glob('*.ics'):
        if p.stem=='special': continue
        for e in Calendar.from_ical(p.read_bytes()).walk('VEVENT'):
            if str(e.get('uid','')).endswith('@special-sports'): continue
            a=e.decoded('dtstart'); d=a.astimezone(ZoneInfo('Australia/Sydney')).date() if isinstance(a,datetime) and a.tzinfo else a.date() if isinstance(a,datetime) else a; existing.append((str(e.get('summary','')),d))
    # Prefer structured timed entries over curated date-only entries, retaining seed UID.
    for seed in seeds:
        for r in rows:
            if (norm(seed['title'])==norm(r['title']) or (r['id'].startswith('boxing:') and all(norm(n) in norm(seed['title']) for n in r.get('teams',[])) and r.get('teams'))) and abs((day(seed['start'])-day(r['start'])).days)<=1:
                r['id']=seed['id'];
                if not seed['id'].startswith('boxing:'): seed.update(r)
                else: r.update(seed)
                break
    selected=dedup([r for r in seeds+rows if day(r['start'])>=today-timedelta(days=7)],existing)
    publish(selected)
    if not args.offline:
        cache.write_text(json.dumps(list({r['id']:r for r in rows}.values()),indent=2)); state.write_text(json.dumps({'checked':now.isoformat(),'successful_queries':successes,'errors':errors,'count':len(selected),'coverage':'partial','note':'Curated events require manual review; ESPN finals and conservative two-source boxing discovery; boxing cancellations require manual review.'},indent=2))
    print('Special events:',len(selected),'source errors:',len(errors))
if __name__=='__main__': main()
