from datetime import datetime, timedelta
from copy import deepcopy

def preserve_time(old, new):
    # Only preserve a known time if the date and matchup still agree.
    a,b=old.decoded('dtstart'),new.decoded('dtstart')
    if not isinstance(a,datetime) or isinstance(b,datetime):
        return new
    def title(e):
        return str(e.get('summary','')).removesuffix(' — Time TBC').removesuffix(' — Kickoff TBC')
    # UTC date alone is insufficient for venue-local dates; be conservative.
    if a.date()!=b or title(old)!=title(new):
        return new
    result=deepcopy(old)
    if "sequence" in result: del result["sequence"]
    return result

def recent_unresolved(path, now):
    from icalendar import Calendar
    try:
        events=Calendar.from_ical(path.read_bytes()).walk('VEVENT')
        return any(not isinstance(d,datetime) and now.date()-timedelta(days=1)<=d<=now.date()+timedelta(days=1) for d in (e.decoded('dtstart') for e in events))
    except (OSError, ValueError, KeyError):
        return False
