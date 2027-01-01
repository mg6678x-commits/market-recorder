import requests,pickle,time,datetime as dt,os;from concurrent.futures import ThreadPoolExecutor
S=requests.Session();B='https://site.api.espn.com/apis/site/v2/sports/'
L={'NFL':('football/nfl','2024-08-01',''),'NBA':('basketball/nba','2024-10-01',''),'NHL':('hockey/nhl','2024-09-20',''),'WNBA':('basketball/wnba','2024-05-01',''),'MLB':('baseball/mlb','2025-02-20',''),'NCAAF':('football/college-football','2024-08-20','&groups=80'),'NCAAMB':('basketball/mens-college-basketball','2025-10-25','&groups=50'),'NCAAWB':('basketball/womens-college-basketball','2025-10-25','&groups=50')}
for k,p in dict(EPL='eng.1',MLS='usa.1',LALIGA='esp.1',SERIEA='ita.1',BUNDESLIGA='ger.1',LIGUE1='fra.1',UCL='uefa.champions',LIGAMX='mex.1').items():L[k]=('soccer/'+p,'2025-07-15','')
OUT='espn2.pkl';G=pickle.load(open(OUT,'rb')) if os.path.exists(OUT) else {}
def get(u):
  for i in range(5):
    try:
      r=S.get(u,timeout=25)
      if r.ok:return r.json()
      if r.status_code in(400,404):return None
    except Exception:pass
    time.sleep(2*(i+1))
def day(a):
  k,d=a;p,_,x=L[k];j=get(f'{B}{p}/scoreboard?dates={d:%Y%m%d}&limit=500{x}');o=[]
  for e in (j or {}).get('events',[]):
    try:
      c=e['competitions'][0];t={q['homeAway']:q for q in c['competitors']};f=lambda s:(t[s]['team'].get('abbreviation'),t[s]['team']['id'],float(t[s].get('score') or 0),t[s]['team'].get('displayName'),(t[s].get('curatedRank') or {}).get('current'))
      o.append(dict(lg=k,id=e['id'],t=dt.datetime.fromisoformat(e['date'].replace('Z','+00:00')).timestamp(),done=c['status']['type']['completed'],neutral=c.get('neutralSite',False),st=(e.get('season') or {}).get('type'),slug=(e.get('season') or {}).get('slug'),note=' '.join(n.get('headline','') for n in c.get('notes',[]))[:90],conf=c.get('conferenceCompetition'),home=f('home'),away=f('away')))
    except Exception:pass
  return o
for k,v in L.items():
  if any(x[0]==k for x in G):continue
  a=dt.date.fromisoformat(v[1]);J=[(k,a+dt.timedelta(i)) for i in range((dt.date(2026,12,31)-a).days+1)]
  with ThreadPoolExecutor(8) as ex:
    for o in ex.map(day,J):
      for g in o:G[(g['lg'],g['id'])]=g
  import collections;print(k,sum(x[0]==k for x in G),collections.Counter(g['st'] for x,g in G.items() if x[0]==k),flush=True);pickle.dump(G,open(OUT,'wb'))
print('finished',flush=True)
