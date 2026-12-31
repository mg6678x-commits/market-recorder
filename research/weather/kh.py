import pandas as pd,numpy as np,time,sys,threading
import kal
from concurrent.futures import ThreadPoolExecutor
g=kal.g;M=[]
t0=time.time()
for (s,k),ser in kal.SER.items():
  cur=None
  while True:
    q=dict(series_ticker=ser,limit=1000)
    if cur:q['cursor']=cur
    r=g('historical/markets',gap=1.0,**q)
    if not r or not r['markets']:break
    for x in r['markets']:
      try:M.append(kal.rows(x,s,k))
      except Exception:pass
    cur=r.get('cursor')
    if not cur or M[-1]['date']<pd.Timestamp('2026-05-01'):break
  print(s,k,len(M),M[-1]['date'] if M else '',round(time.time()-t0),flush=True)
M=pd.DataFrame(M).drop_duplicates('ticker');M=M[(M.date>='2026-05-01')&(M.date<'2026-11-13')];M.to_pickle('kh_mk.pkl');print(len(M),M.groupby(['st','kind']).ev.nunique().to_dict())
