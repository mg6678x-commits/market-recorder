"""Real scores and schedules (ESPN): for team strength, rest days, back-to-backs, home court and scoring pace. Plus opening sportsbook lines."""
import requests,pickle,time,datetime as dt
from concurrent.futures import ThreadPoolExecutor
S=requests.Session();B='https://site.api.espn.com/apis/site/v2/sports/'
L={'NBA':('basketball/nba','2026-10-15',''),'NHL':('hockey/nhl','2026-10-01',''),'NCAAMB':('basketball/mens-college-basketball','2026-11-01','&groups=50'),'NCAAWB':('basketball/womens-college-basketball','2026-11-01','&groups=50'),'NFL':('football/nfl','2026-09-01',''),'NCAAF':('football/college-football','2026-08-20','&groups=80')}
def get(u):
  for i in range(5):
    try:
      r=S.get(u,timeout=25)
      if r.ok:return r.json()
      if r.status_code==404:return None
    except Exception:pass
    time.sleep(2*(i+1))
def day(a):
  k,d=a;p,_,x=L[k];j=get(f'{B}{p}/scoreboard?dates={d:%Y%m%d}&limit=500{x}');o=[]
  for e in (j or {}).get('events',[]):
    c=e['competitions'][0];t={q['homeAway']:q for q in c['competitors']}
    if 'home' not in t or 'away' not in t:continue
    f=lambda s:(t[s]['team'].get('abbreviation'),t[s]['team']['id'],float(t[s].get('score') or 0),[float(z.get('value') or 0) for z in t[s].get('linescores',[])])
    o.append(dict(lg=k,id=e['id'],t=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).timestamp(),done=c['status']['type']['completed'],neutral=c.get('neutralSite',False),home=f('home'),away=f('away')))
  return o
J=[(k,dt.date.fromisoformat(v[1])+dt.timedelta(i)) for k,v in L.items() for i in range((dt.date(2026,12,31)-dt.date.fromisoformat(v[1])).days+1)]
G={}
with ThreadPoolExecutor(6) as ex:
  for o in ex.map(day,J):
    for g in o:G[(g['lg'],g['id'])]=g
import collections;print(collections.Counter(k[0] for k in G),flush=True);pickle.dump(G,open('espn.pkl','wb'))
def odds(k):
  j=get(f'{B}{L[k[0]][0]}/summary?event={k[1]}');return k,(j or {}).get('pickcenter')
need=[k for k,g in G.items() if g['t']>1795300000 and g['done'] and k[0] in('NBA','NHL','NFL','NCAAF','NCAAMB')]
print('odds for',len(need),flush=True);O={}
with ThreadPoolExecutor(6) as ex:
  for i,(k,p) in enumerate(ex.map(odds,need)):
    O[k]=p
    if i==0:print(str(p)[:1500],flush=True)
    if i%300==299:pickle.dump(O,open('odds.pkl','wb'));print(i+1,flush=True)
pickle.dump(O,open('odds.pkl','wb'));print('finished',sum(bool(v) for v in O.values()),flush=True)
