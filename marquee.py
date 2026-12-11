"""Route curated/discovered events after ordinary feeds refresh."""
from pathlib import Path
from copy import deepcopy
import re
from special_events import norm, day
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'public'
FEEDS=('spurs','ufc','messi','epl','laliga','ucl','squash','marathons','special')
def destination(title):
    t=title.lower()
    if re.search(r'\bboxing\b|\bmain card\b|\bmma\b|\bone championship\b|\brizin\b|\bpfl\b',t): return 'ufc'
    if re.search(r'\bnba\b|\bfiba\b|\bbasketball\b',t): return 'spurs'
    if 'messi' in t: return 'messi'
    if re.search(r'\bfa cup\b|\bleague cup\b|\bcarabao cup\b',t): return 'epl'
    if re.search(r'copa del rey|spanish super cup',t): return 'laliga'
    if re.search(r'fifa|uefa|copa am.rica|club world cup',t): return 'ucl'
    if 'squash' in t: return 'squash'
    if 'marathon' in t: return 'marathons'
    return 'special'
def managed(e): return str(e.get('uid','')).endswith('@special-sports')
def route(out=OUT):
    from icalendar import Calendar
    master=out/'marquee-master.cache'
    if not master.exists(): raise ValueError('Missing marquee master; refusing to change feeds')
    events=Calendar.from_ical(master.read_bytes()).walk('VEVENT')
    calendars={f:Calendar.from_ical((out/(f+'.ics')).read_bytes()) for f in FEEDS}
    for cal in calendars.values():
        cal.subcomponents=[e for e in cal.subcomponents if not managed(e)]
    base=[e for cal in calendars.values() for e in cal.walk('VEVENT')]
    def eday(e):
        a=e.decoded('dtstart'); return day(a.isoformat())
    counts={f:0 for f in FEEDS}
    for e in events:
        title=str(e['summary']); teams=str(e.get('x-marquee-teams','')).split('|')
        if any(abs((eday(e)-eday(b)).days)<=1 and (norm(title)==norm(str(b.get('summary',''))) or (len(teams)==2 and all(n and norm(n) in norm(str(b.get('summary',''))) for n in teams))) for b in base): continue
        f=destination(title); item=deepcopy(e)
        item['summary']='⭐ '+title
        calendars[f].add_component(item); counts[f]+=1
    payloads={f:c.to_ical() for f,c in calendars.items()}
    for p in payloads.values(): Calendar.from_ical(p)
    for f,p in payloads.items():
        target=out/(f+'.ics'); tmp=target.with_suffix('.route-tmp'); tmp.write_bytes(p); tmp.replace(target)
    print('Marquee additions:',counts)
if __name__=='__main__': route()
