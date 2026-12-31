import requests,json,time,threading,pickle,numpy as np,sys
from concurrent.futures import ThreadPoolExecutor
E=[e for e in json.load(open('events.json')) if e['endDate'][:10]>='2026-12-10'];rng=np.random.default_rng(3);rng.shuffle(E)
loc=threading.local();stop=time.time()+float(sys.argv[1]);bad=[0]
def S():
  if not hasattr(loc,'s'):loc.s=requests.Session()
  return loc.s
def job(e):
  if time.time()>stop:return None
  out=[]
  M={m['conditionId'].lower():json.loads(m['outcomePrices']) for m in e['markets'] if m.get('outcomePrices')}
  cur=None
  for p in range(200):
    q=dict(event_id=e['id'],limit=1000,taker_only='false')
    if cur:q=dict(cursor=cur,event_id=e['id'],taker_only='false')
    for i in range(6):
      try:r=S().get('https://data-api.polymarket.com/v2/trades',params=q,timeout=40)
      except requests.RequestException:time.sleep(2);continue
      if r.status_code==200:break
      bad[0]+=1;time.sleep(1.5*(i+1))
    else:return None
    d=r.json()
    for t in d['data']:
      o=M.get(t['condition_id'].lower())
      if o is None:continue
      out.append((e['slug'],t['condition_id'],t['proxy_wallet'],t['side'],t['outcome_index'],t['size'],t['price'],t['timestamp'],float(o[t['outcome_index']]),t['transaction_hash'],t['slug']))
    cur=d.get('next_cursor') or (d.get('pagination') or {}).get('next_cursor')
    if not cur or len(d['data'])==0:break
  return e['slug'],out
t0=time.time();R={}
with ThreadPoolExecutor(6) as ex:
  for r in ex.map(job,E):
    if r:R[r[0]]=r[1]
pickle.dump(R,open('trades.pkl','wb'));print('events',len(R),'of',len(E),'trades',sum(map(len,R.values())),'slowed',bad[0],round(time.time()-t0))
