import sys;sys.path.insert(0,'/home/claude/wxlab')
import requests,time,glob,pickle,os,re,datetime as dt,pandas as pd,numpy as np
K='https://api.elections.kalshi.com/trade-api/v2/';S=requests.Session();n4=[0]
def g(p,**q):
  for i in range(14):
    try:r=S.get(K+p,params=q,timeout=30)
    except requests.RequestException:time.sleep(2);continue
    if r.status_code==200:return r.json()
    if r.status_code!=429:print(p,r.status_code,r.text[:100]);return None
    n4[0]+=1;time.sleep(float(r.headers.get('x-ratelimit-reset',2))+.2)
D='/home/claude/mg6678x-commits/tennis-bot/data/weather/'
P=pd.concat([pd.read_csv(f,low_memory=False) for f in sorted(glob.glob(D+'prices_*.csv'))]);P=P[P.kind.isin(['high','low'])&P.date.isin(['2026-12-28','2026-12-29','2026-12-30','2026-12-31'])]
P['t']=pd.to_datetime(P.ts,utc=True,format='ISO8601').astype('datetime64[ms, UTC]').astype('int64')/1000
for c in('lo','hi','bid','ask'):P[c]=pd.to_numeric(P[c],errors='coerce')
import kal
SER=kal.SER;m=P.drop_duplicates('market');T={}
for r in m.itertuples():
  s=SER.get((r.station,r.kind))
  if not s:continue
  e=f"{s}-{pd.Timestamp(r.date).strftime('%y%b%d').upper()}"
  T[r.market]=f'{e}-B{(r.lo+r.hi)/2:.1f}' if r.lo>-900 and r.hi<900 else f'{e}-T{int(r.lo-1)}' if r.hi>900 else f'{e}-T{int(r.hi+1)}'
P['ticker']=P.market.map(T);P=P.dropna(subset=['ticker']);P.to_pickle('pus2.pkl')
# only ranges that were ever in play on Polymarket US
q=P.assign(mid=(P.bid+P.ask)/2).groupby('ticker').mid.agg(['max','min']);L=q[(q['max']>.08)&(q['min']<.92)].index.tolist();print('tickers to pull',len(L))
F='ktr.pkl';R=pickle.load(open(F,'rb')) if os.path.exists(F) else {};stop=time.time()+float(sys.argv[1])
for k in L:
  if k in R or time.time()>stop:continue
  cur=None;out=[]
  for p in range(12):
    a=dict(ticker=k,limit=1000)
    if cur:a['cursor']=cur
    d=g('markets/trades',**a)
    if d is None:break
    out+=[(x['created_time'],x.get('yes_price_dollars'),x.get('count_fp'),x.get('taker_side') or x.get('taker_outcome_side')) for x in d['trades']];cur=d.get('cursor')
    if not cur or not d['trades']:break
  R[k]=out
pickle.dump(R,open(F,'wb'));print('have',len(R),'with trades',sum(1 for v in R.values() if v),'trades',sum(map(len,R.values())),'slowed',n4[0]);k=next((k for k in R if R[k]),None);print(k,R[k][:2] if k else '')
