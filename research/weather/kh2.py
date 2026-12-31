import sys;sys.path.insert(0,'/home/claude/market-recorder/weather')
import pandas as pd,numpy as np,time,threading,requests,os
from concurrent.futures import ThreadPoolExecutor
from live import chance
M=pd.read_pickle('kh_mk.pkl').drop(columns=['rule']);P=pd.read_pickle('oos.pkl');e=P[P.when=='eve'][['st','kind','date','p']]
A=M.merge(e,on=['st','kind','date']);A['q']=[chance(a,b,p,1.9) for a,b,p in zip(A.lo,A.hi,A.p)]
A['rk']=A.groupby('ev').q.rank(ascending=False,method='first');A=A[A.rk<=3]
rng=np.random.default_rng(7);days=rng.permutation(sorted(A.date.unique()));A['o']=A.date.map({d:i for i,d in enumerate(days)});A=A.sort_values(['o','ev'])   # random day order, so stopping early is still a fair sample
S=requests.Session();gap=float(sys.argv[2]);lim=float(sys.argv[1]);t0=time.time();out=[];n=bad=0
done=set(pd.read_pickle('kh_px.pkl').ticker) if os.path.exists('kh_px.pkl') else set();old=pd.read_pickle('kh_px.pkl').values.tolist() if done else []
for r in A.itertuples():
  if r.ticker in done:continue
  if time.time()-t0>lim:break
  a=int((r.date-pd.Timedelta(hours=6)).timestamp());b=int((r.date-pd.Timedelta(hours=2)).timestamp())
  for i in range(8):
    try:x=S.get(f'https://api.elections.kalshi.com/trade-api/v2/historical/markets/{r.ticker}/candlesticks',params=dict(start_ts=a,end_ts=b,period_interval=60),timeout=30)
    except requests.RequestException:time.sleep(2);continue
    if x.status_code==429:bad+=1;time.sleep(1+i);continue
    break
  n+=1
  if x.status_code==200:
    c=[k for k in x.json().get('candlesticks',[]) if k['end_period_ts']<=b]
    if n==1:print(x.text[:300])
    if c:
      f=lambda z:z.get('close_dollars',z.get('close'));out.append([r.ticker,c[-1]['end_period_ts'],f(c[-1]['yes_bid']),f(c[-1]['yes_ask'])])
    else:out.append([r.ticker,None,None,None])
  time.sleep(gap)
D=pd.DataFrame(old+out,columns=['ticker','ts','bid','ask']);D.to_pickle('kh_px.pkl');print('asked',n,'slowed',bad,'have',len(D),'of',len(A),'days',A[A.ticker.isin(D.ticker)].date.nunique(),round(n/(time.time()-t0),2),'/s')
