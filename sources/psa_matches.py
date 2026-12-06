import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from bs4 import BeautifulSoup

ZONES = {'Hong Kong':'Asia/Hong_Kong','Karachi':'Asia/Karachi','Cleveland':'America/New_York','New York City':'America/New_York','Washington':'America/New_York','Detroit':'America/Detroit','Cincinnati':'America/New_York','Mumbai':'Asia/Kolkata','Houston':'America/Chicago','Palmerston North':'Pacific/Auckland','Toronto':'America/Toronto','Brisbane':'Australia/Brisbane','Calgary':'America/Edmonton','Pittsburgh':'America/New_York','Chicago':'America/Chicago','Zurich':'Europe/Zurich','Zürich':'Europe/Zurich','El Gouna':'Africa/Cairo','Birmingham':'Europe/London'}

def parse_draw(html, url, name, location, today):
    soup=BeautifulSoup(html,'html.parser')
    draw=soup.select_one('#draw')
    if draw is None: return []
    zone=ZONES.get(location.split(',')[0].strip())
    rows=[]
    for group in draw.select('.gender_tabs'):
        classes=group.get('class',[])
        gender='Women' if 'womens' in classes else 'Men' if 'mens' in classes else None
        if not gender: continue
        for rnd in group.select('.round'):
            heading=rnd.select_one('.round-heading')
            if not heading: continue
            label=heading.get_text(' ',strip=True)
            if not re.fullmatch(r'round\s+(?:[2-9]|[1-9][0-9]+)|quarter\s*finals?|semi\s*finals?|finals?|group stage',label,re.I): continue
            for i,m in enumerate(rnd.select('.match')):
                players=m.select('.match-player')
                names=[p.get('title','').strip() for p in players]
                if len(names)!=2 or any(not n or n.lower() in ('tbd','bye','tbc','unknown') for n in names): continue
                stamp=m.select_one('.match-details-date')
                if not stamp: continue
                raw=stamp.get_text(' ',strip=True)
                match=re.search(r'(\d{1,2} [A-Za-z]{3} \d{4})(?:\s*•\s*(\d{2}:\d{2}))?',raw)
                if not match: continue
                day=datetime.strptime(match[1],'%d %b %Y').date()
                if day<today: continue
                start=day
                if zone and match[2] and match[2]!='00:00':
                    start=datetime.strptime(match[1]+' '+match[2],'%d %b %Y %H:%M').replace(tzinfo=ZoneInfo(zone)).astimezone(timezone.utc)
                title=f'{names[0]} vs {names[1]} — {name} ({gender}, {label})'
                notes='Estimated duration: 60 minutes. Source time assumed venue-local.' if isinstance(start,datetime) else 'Time TBC; source time absent, midnight placeholder or venue timezone unknown.'
                if not isinstance(start,datetime): title+=' — Time TBC'
                rows.append((f'psa-match:{url}:{gender}:{label}:{i}',title,start,start+timedelta(hours=1) if isinstance(start,datetime) else start+timedelta(days=1),notes,location))
    return rows
