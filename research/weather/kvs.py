import sys;sys.path.insert(0,'/home/claude/market-recorder/weather')
import pandas as pd,numpy as np,lightgbm as lgb
import train as T,features as X
from live import chance
R=pd.read_pickle('table.pkl').dropna(subset=['res']);fs=T.SETS['+ European AI']
M=pd.read_pickle('kal_mk.pkl');C=pd.read_pickle('kal_px.pkl')
for c in('bid','ask'):C[c]=pd.to_numeric(C[c],errors='coerce')
C=C.sort_values('ts');P=[]
for (w,k),G in R.groupby(['when','kind']):
  O=[]
  for m in pd.date_range('2026-05-01','2026-12-01',freq='MS'):
    te=G[(G.date>=m)&(G.date<m+pd.offsets.MonthBegin(1))].copy();te['p']=T.pred(T.fit(G[G.date<m-pd.Timedelta(days=2)],fs),te,fs);te['ae']=(te.y-te.p).abs()
    if len(O)>=3:
      past=pd.concat(O);past=past[past.date<m-pd.Timedelta(days=2)];s=lgb.train({**T.P,'num_leaves':6,'min_data_in_leaf':120},lgb.Dataset(past[fs],past.ae),80);sc=((past.y-past.p)/(1.25*np.clip(s.predict(past[fs]),.7,None))).std()
      te['sd']=1.25*np.clip(s.predict(te[fs]),.7,None)*sc
    O.append(te)
  P.append(pd.concat(O))
P=pd.concat(P);P.to_pickle('oos.pkl')
Z=[]
for w in('eve','morn'):
  h=-2 if w=='eve' else 13
  A=M.assign(t=(M.date.astype('datetime64[s]').astype('int64')+h*3600));q=C.merge(A[['ticker','t']],on='ticker');q=q[(q.ts<=q.t)&(q.ts>q.t-4*3600)].drop_duplicates('ticker',keep='last')
  A=A.merge(q[['ticker','bid','ask']],on='ticker').assign(when=w);Z.append(A.merge(P[P.when==w][['st','kind','date','y','nbm','p','sd']],on=['st','kind','date']))
Z=pd.concat(Z).dropna(subset=['sd'])
Z['val']=pd.to_numeric(Z.val,errors='coerce');e=Z.drop_duplicates(['when','ev']);print('result matches official report',((e.val-e.y).abs()<.6).mean().round(3),len(e))
Z['ours']=[chance(a,b,p,s) for a,b,p,s in zip(Z.lo,Z.hi,Z.p,Z.sd)]
Z['mid']=(Z.bid+Z.ask)/2;g=Z.groupby(['when','ev']);Z=Z[(g.mid.transform('sum')>.8)&(g.mid.transform('sum')<1.3)&(g.won.transform('sum')==1)];Z['mk']=Z.mid/Z.groupby(['when','ev']).mid.transform('sum')
Z['off']=[chance(a,b,p,2.4) for a,b,p in zip(Z.lo,Z.hi,Z.nbm)]
Z['c']=np.where(Z.lo<-900,Z.hi-1,np.where(Z.hi>900,Z.lo+1,(Z.lo+Z.hi)/2));Z['x']=Z.c*Z.mk;Z.to_pickle('kvs.pkl')
def bets(g,col,th,fee=.0695):
  o=[]
  for r in g.itertuples():
    q=getattr(r,col)
    for s,pr,px,won in(('Y',q,r.ask,r.won),('N',1-q,1-r.bid,1-r.won)):
      if .03<px<.97 and pr-px-fee*px*(1-px)>=th:o.append((r.date,(won-px-fee*px*(1-px))/px,s,px,won))
  return pd.DataFrame(o,columns=['d','r','s','px','won'])
def report(g,n):
  e=g.groupby(['when','ev']).agg(y=('y','first'),p=('p','first'),n=('nbm','first'),m=('x','sum'),d=('date','first'))
  b=lambda c:((g[c]-g.won)**2);dd=(b('ours')-b('mk')).groupby(g.date).sum()/len(g)*g.date.nunique()
  print(f"{n:14s} city-days {len(e)} | miss official {(e.y-e.n).abs().mean():.2f} ours {(e.y-e.p).abs().mean():.2f} market {(e.y-e.m).abs().mean():.2f} | odds error official {b('off').mean():.4f} ours {b('ours').mean():.4f} market {b('mk').mean():.4f} (t {dd.mean()/(dd.std()/len(dd)**.5):+.1f}) mix {(((g.ours+g.mk)/2-g.won)**2).mean():.4f}")
  for th in(.03,.05,.08,.12):
    t=bets(g,'ours',th)
    if len(t):
      dy=t.groupby('d').r.sum();rng=np.random.default_rng(1);D=t.d.unique();G={d:t[t.d==d].r.values for d in D};bs=[np.concatenate([G[d] for d in rng.choice(D,len(D))]).mean() for _ in range(1000)]
      print(f"    edge {int(th*100)}%+: {len(t)} bets, won {100*t.won.mean():.0f}%, ROI {100*t.r.mean():+.1f}% (90% range {100*np.quantile(bs,.05):+.0f} to {100*np.quantile(bs,.95):+.0f})")
if __name__=='__main__':
  for (w,k),g in Z.groupby(['when','kind']):report(g,f'{w} {k}')
  report(Z,'all');print('spread median',(Z.ask-Z.bid)[(Z.mid>.05)&(Z.mid<.95)].median())
