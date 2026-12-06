import re
import unicodedata
from datetime import datetime, timedelta

INTERVALS = dict(laliga=6,epl=6,ucl=6,spurs=3,messi=6,tennis=1,ufc=3,squash=1,marathons=24)
LIMITATIONS = dict(messi='Team fixtures only; participation and competition completeness unverified',tennis='Match coverage unverified; empty feed is not proof of no matches',squash='Mens individual matches from quarterfinals; venue-local time assumption; unknown times TBC; coverage not independently verified',ufc='Card sections only; bout lists unavailable',marathons='Race dates only; elite starts unverified',ucl='Knockout metadata coverage unverified',laliga='45-day horizon; independent completeness unverified',epl='45-day horizon; independent completeness unverified',spurs='Regular-season schedule; postseason coverage unverified')

def normalize(s):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower())

def knockout(stage):
    return bool(re.search(r'knockout|round of 16|quarter.?final|semi.?final|\bfinal\b|play.?off',stage,re.I))

def due(previous, now, hours):
    try:
        return now-datetime.fromisoformat(previous)>=timedelta(hours=hours)
    except (ValueError,TypeError):
        return True

NORMAL = dict(laliga=12,epl=12,ucl=12,spurs=6,messi=12,tennis=12,ufc=6,squash=12,marathons=24)
ACTIVE = dict(laliga=2,epl=2,ucl=2,spurs=1,messi=.5,tennis=.5,ufc=.5,squash=.5,marathons=3)

def interval(name, now, windows):
    # Windows are UTC-aware start/end pairs; all-day events are conservative.
    lead = dict(laliga=24,epl=24,ucl=24,spurs=24,messi=2,tennis=24,ufc=24,squash=24,marathons=168)[name]
    if any(start-timedelta(hours=lead) <= now <= end for start,end in windows):
        return ACTIVE[name]
    # Empty tennis/Messi feeds cannot signal an imminent event.
    if not windows and name in ('tennis','messi'):
        return 6
    return NORMAL[name]
