import pandas as pd,numpy as np,json
T=pd.read_pickle('T2.pkl');T['d']=pd.to_datetime(T.ev.str.extract(r'on-(\w+-\d+-\d{4})$')[0],format='%B-%d-%Y')
cut=pd.Timestamp('2026-12-20')
f=lambda g:g.groupby('w').agg(pl=('pl','sum'),cost=('cost','sum'),n=('pl','size'),ev=('ev','nunique'))
A,B=f(T[T.d<cut]),f(T[T.d>=cut]);J=A.join(B,lsuffix='1',rsuffix='2',how='inner');J=J[(J.n1>=20)&(J.n2>=20)]
print('traders active in both halves',len(J),'corr of return rank',round((J.pl1/J.cost1).rank().corr((J.pl2/J.cost2).rank()),3))
o=J.sort_values('pl1',ascending=False)
for n,g in(('top 25 winners of 1st half',o.head(25)),('top 26-100',o.iloc[25:100]),('middle',o.iloc[100:-100]),('bottom 100 losers',o.tail(100))):
  print(f"{n:28s} 1st half ${g.pl1.sum():9.0f} ({100*g.pl1.sum()/g.cost1.sum():+.1f}%) | 2nd half ${g.pl2.sum():9.0f} ({100*g.pl2.sum()/g.cost2.sum():+.1f}%), {100*(g.pl2>0).mean():.0f}% profitable again")
W=f(T);W['t']=T.groupby(['w','ev']).pl.sum().groupby('w').agg(lambda x:x.mean()/(x.std()/len(x)**.5) if len(x)>5 else np.nan)
S=W[(W.t>3)&(W.pl>300)].sort_values('pl',ascending=False);print('\nconsistent winners (t>3, >$300):',len(S),'total',round(S.pl.sum()),'expected by luck about',round((W.ev>5).sum()*.0013))
names={}
g=T[T.w.isin(S.index)];d=[]
for w,x in g.groupby('w'):
  y=x.groupby(['cid','oi']).apply(lambda z:pd.Series(dict(b=z[z.side=='BUY']['size'].sum(),s=z[z.side=='SELL']['size'].sum())))
  p=x.assign(b=pd.cut(x.q,[0,.1,.5,.9,.98,1])).groupby('b',observed=False).pl.sum();c=x.assign(b=pd.cut(x.q,[0,.1,.5,.9,.98,1])).groupby('b',observed=False).cost.sum()
  d.append(dict(w=w[:8],pl=round(x.pl.sum()),roi=round(100*x.pl.sum()/x.cost.sum(),1),t=round(W.t[w],1),events=x.ev.nunique(),cities=x.city.nunique(),trades=len(x),maker=round(100*(1-(x.tk*x.cost).sum()/x.cost.sum())),avg=round(x.cost.mean(),1),sold=round(100*y.s.sum()/y.b.sum()) if y.b.sum() else 0,hmed=round(np.average(x.h.fillna(0),weights=x.cost),1),cost_mix='/'.join(f'{100*v/c.sum():.0f}' for v in c),pl_mix='/'.join(f'{v:.0f}' for v in p),us=round(100*x[x.us].cost.sum()/x.cost.sum())))
D=pd.DataFrame(d).sort_values('pl',ascending=False);pd.set_option('display.width',250);print('price bands: <10c / 10-50 / 50-90 / 90-98 / 98+');print(D.head(40).to_string(index=False));D.to_pickle('win.pkl');S.to_pickle('S.pkl')
