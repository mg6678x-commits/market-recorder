import pandas as pd,numpy as np,bisect
T=pd.read_pickle('T2.pkl');T['d']=pd.to_datetime(T.ev.str.extract(r'on-(\w+-\d+-\d{4})$')[0],format='%B-%d-%Y');S=pd.read_pickle('S.pkl');D=pd.read_pickle('win.pkl')
W=T[T.w.isin(S.index)];sp=[w for w in S.index if D[D.w==w[:8]].iloc[0].maker<=35 and 5<=D[D.w==w[:8]].iloc[0].hmed<=18];print('day traders among consistent winners',len(sp),'profit',round(S.loc[sp].pl.sum()))
X=T[T.w.isin(sp)&(T.tk==1)&(T.h>5)&(T.h<20)&T.q.between(.05,.97)];O=T[(T.tk==1)&(T.h>5)&(T.h<20)&T.q.between(.05,.97)&~T.w.isin(sp)]
m=lambda g:((g.ts%3600)//300).value_counts(normalize=True).sort_index().mul(100).round(0).astype(int).tolist()
print('share of trades by 5-min slot of the hour');print(' winners all',m(X));print(' everyone  ',m(O))
for c in X.city.value_counts().head(12).index:print(f'  {c:14s}',m(X[X.city==c]),'others',m(O[O.city==c]),len(X[X.city==c]))
# price path after their buys: effective price of same outcome from all later trades in that market
T=T.sort_values('ts');G={k:(g.ts.values,np.where(g.oi==0,g.price,1-g.price)) for k,g in T.groupby('cid')}
def path(g,offs):
  r=[]
  for x in g.itertuples():
    t,p=G[x.cid];yes=(x.oi==0)==(x.side=='BUY');f=lambda s:(p[bisect.bisect_right(t,s)-1] if yes else 1-p[bisect.bisect_right(t,s)-1]);b=bisect.bisect_left(t,x.ts)-1
    if b<0:continue
    pre=p[b] if yes else 1-p[b];r.append([pre-x.q]+[f(x.ts+o)-x.q for o in offs]+[x.win-x.q])
  return np.array(r)
offs=[30,120,600,1800,7200];n=lambda g:g.sample(min(len(g),6000),random_state=1)
for a,g in(('winners',n(X)),('everyone else',n(O))):
  r=path(g,offs);print(f'{a:14s} n {len(r)} avg price paid {g.q.mean():.2f} | cents vs their price: just before {100*r[:,0].mean():+.1f}',' '.join(f'{o}s {100*r[:,i+1].mean():+.1f}' for i,o in enumerate(offs)),f'| at result {100*r[:,-1].mean():+.1f}')
# copy test: pick winners from first half only, copy in second half
cut=pd.Timestamp('2026-12-20');A=T[T.d<cut];e=A.groupby(['w','ev']).pl.sum().groupby('w').agg(['sum','mean','std','size']);e['t']=e['mean']/(e['std']/e['size']**.5);pick=e[(e.t>2.5)&(e['sum']>200)&(e['size']>=12)].index
B=T[(T.d>=cut)&T.w.isin(pick)&(T.tk==1)&T.q.between(.05,.97)&(T.cost>=5)];print('\ncopy test: followed',len(pick),'traders; their own 2nd-half profit',round(T[(T.d>=cut)&T.w.isin(pick)].pl.sum()))
TK=T[(T.tk==1)&~T.w.isin(pick)];TK=TK.assign(yes=(TK.oi==0)==(TK.side=='BUY'));H={k:(g.ts.values,g.q.values) for k,g in TK.groupby(['cid','yes'])}
for lag in(5,30,60):
  r=[];seen=set()
  for x in B.itertuples():
    yes=(x.oi==0)==(x.side=='BUY')
    if (x.cid,yes) in seen or (x.cid,yes) not in H:continue
    t,q=H[(x.cid,yes)];i=bisect.bisect_left(t,x.ts+lag)
    if i<len(t) and t[i]-x.ts<900:seen.add((x.cid,yes));r.append((x.d,(x.win-q[i]-.05*q[i]*(1-q[i]))/q[i],q[i]-x.q))
  r=pd.DataFrame(r,columns=['d','r','s']);dd=r.groupby('d').r.mean();print(f'  copy {lag}s later: {len(r)} bets, ROI {100*r.r.mean():+.1f}% (se {100*r.r.std()/len(r)**.5:.1f}), paid {100*r.s.mean():+.1f}c more than them')
