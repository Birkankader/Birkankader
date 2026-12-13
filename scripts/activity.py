"""Render aggregate contribution counts; use labeled public events until a token is configured."""
import datetime as dt
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

root = Path(__file__).resolve().parents[1]
end = dt.datetime.now(dt.timezone.utc).date()
start = end - dt.timedelta(days=30)
counts = {start + dt.timedelta(days=i): 0 for i in range(30)}
token = os.environ.get('CONTRIBUTIONS_TOKEN', '').strip()
if token:
    print('Using authenticated contribution calendar (aggregate counts only).')
    query = """query($from: DateTime!, $to: DateTime!) {
      viewer {
        login
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar { weeks { contributionDays { date contributionCount } } }
        }
      }
    }"""
    variables = {'from': start.isoformat()+'T00:00:00Z',
                 'to': (end-dt.timedelta(days=1)).isoformat()+'T23:59:59Z'}
    req = Request('https://api.github.com/graphql',
                  data=json.dumps({'query':query,'variables':variables}).encode(),
                  headers={'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'kader-portfolio'})
    with urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get('errors') or not result.get('data', {}).get('viewer'):
        raise RuntimeError('Contribution query failed; check token permissions.')
    viewer = result['data']['viewer']
    if viewer['login'].lower() != 'birkankader':
        raise RuntimeError('Contribution token belongs to a different account.')
    for week in viewer['contributionsCollection']['contributionCalendar']['weeks']:
        for entry in week['contributionDays']:
            day = dt.date.fromisoformat(entry['date'])
            if day in counts:
                counts[day] = int(entry['contributionCount'])
    title = 'GitHub contributions / 30 days'
    unit = 'contributions'
    footnote = 'Public + accessible private contribution counts only'
else:
    print('CONTRIBUTIONS_TOKEN is not available; using public events.')
    seen = set()
    partial = False
    for page in range(1, 4):
        request = Request(f'https://api.github.com/users/Birkankader/events/public?per_page=100&page={page}', headers={'Accept':'application/vnd.github+json','User-Agent':'kader-portfolio','Authorization':'Bearer '+os.environ['GITHUB_TOKEN']})
        with urlopen(request, timeout=30) as response:
            events = json.load(response)
        for e in events:
            day = dt.date.fromisoformat(e['created_at'][:10])
            if e['id'] not in seen and day in counts:
                counts[day] += 1
            seen.add(e['id'])
        if len(events)<100 or any(dt.date.fromisoformat(e['created_at'][:10])<start for e in events):
            break
        if page == 3:
            partial = True
    title = 'Public activity / 30 days'
    unit = 'public events'
    footnote = 'Public events only; contribution token not configured' + ('; API limit reached' if partial else '')
for theme in ('light','dark'):
    bg,fg,muted,grid,accent = ('#ECEEE8','#0E110F','#4A504B','#C4CCC1','#2236F5') if theme=='light' else ('#111614','#ECEEE8','#AAB4AA','#34423A','#8492FF')
    maximum=max(1,max(counts.values()))
    bars=''.join(f'<rect x="{52+i*30}" y="{172-max(2,v/maximum*100):.1f}" width="19" height="{max(2,v/maximum*100):.1f}" rx="3" fill="{accent if v else grid}"/>' for i,v in enumerate(counts.values()))
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 236" width="1000" height="236"><rect width="1000" height="236" rx="12" fill="{bg}"/><g font-family="Arial,sans-serif"><text x="50" y="39" font-size="21" font-weight="bold" fill="{fg}">{title}</text><text x="950" y="39" text-anchor="end" font-size="16" fill="{muted}">{sum(counts.values())} {unit}</text><path d="M50 172 H950" stroke="{grid}"/>{bars}<text x="50" y="204" font-size="14" fill="{muted}">{start.isoformat()} – {(end-dt.timedelta(days=1)).isoformat()} UTC</text><text x="950" y="222" text-anchor="end" font-size="12" fill="{muted}">{footnote}</text></g></svg>'
    (root/'assets'/f'activity-{theme}.svg').write_text(svg,encoding='utf-8')
