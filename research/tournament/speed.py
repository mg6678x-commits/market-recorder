"""US-only version: when Kalshi moves first, buy the cheap side on Polymarket US. Real sizes, judged by Kalshi's price 5 minutes later."""
import glob,numpy as np,pandas as pd
R='/home/claude/market-recorder/data/lag/';rd=lambda k:pd.concat([pd.read_csv(f) for f in sorted(glob.glob(R+k+'/*'))],ignore_index=True)
F,Q,P=rd('offers'),rd('quotes'),rd('pairs').drop_duplicates('market',keep='last').set_index('market');print(F.side.unique(),F.head(3).to_string())
fee=lambda p:.0695*p*(1-p);K={m:g.sort_values('ts') for m,g in Q[Q.site=='K'].groupby('market')}
def later(m,t,s):
  g=K.get(m)
  if g is None:return np.nan
  i=np.searchsorted(g.ts.values,t+s,'right')-1;return np.nan if i<0 else (g.bid.values[i]+g.ask.values[i])/2
F=F.sort_values(['market','side','ts']).reset_index(drop=True);F['new']=(F.market!=F.market.shift())|(F.side!=F.side.shift())|(F.ts.diff()>5);F['run']=F.new.cumsum();F['age']=F.ts-F.groupby('run').ts.transform('min');F['grp']=F.market.map(P.group)
up=F.side.astype(str).str.lower().isin(['yes','long','up','buy']);print('yes-like sides',up.mean().round(2));v=np.array([later(m,t,300) for m,t in zip(F.market,F.ts)]);F['v5']=np.where(up,v,1-v);F['gain']=F.v5-F.price-fee(F.price);F=F[F.gain.notna()]
def s(d,cap=20):
  d=d[d.qty>=1];q=d.qty.clip(upper=cap);g=d.market
  if len(d)<5:return '%d few'%len(d)
  A=pd.DataFrame(dict(m=g,x=q*d.gain,w=q*d.price)).groupby('m').sum().values;i=np.random.default_rng(1).integers(0,len(A),(2000,len(A)));z=A[i,0].sum(1);return '%4d buys, middle size %.0f, avg %+.1fc a share, total $%.2f on $%.0f staked (range $%.0f to $%.0f), %d games'%(len(d),d.qty.median(),100*(q*d.gain).sum()/q.sum(),A[:,0].sum(),A[:,1].sum(),np.quantile(z,.05),np.quantile(z,.95),len(A))
a=F[F.new];print('edge seen avg %.1fc'%(100*a.edge.mean()));print('first look (need to beat 2 s):',s(a));b=F[(F.age>1)&(F.age<3.5)].drop_duplicates('run');print('still there ~2 s later:       ',s(b));c=F[(F.age>=3.5)].drop_duplicates('run');print('still there 4 s+ later:       ',s(c))
for e in(.02,.03,.05):print('edge %dc+ | first look'%(100*e),s(a[a.edge>=e]),'| 2 s later',s(b[b.edge>=e]))
for k,g in a.groupby('grp'):print(k,s(g))
h=(F.ts.max()-F.ts.min())/3600;print('hours',round(h,1))
print('\n===== stress test');last={m:(g.ts.values[-1],(g.bid.values[-1]+g.ask.values[-1])/2) for m,g in K.items()};import requests,time
T={m:P.ticker.get(m) for m in F.market.unique()};res={};S=requests.Session();tk=[t for t in T.values() if t]
for i in range(0,len(tk),50):
  for _ in range(8):
    r=S.get('https://api.elections.kalshi.com/trade-api/v2/markets',params=dict(tickers=','.join(tk[i:i+50]),limit=100),timeout=20)
    if r.ok:break
    time.sleep(4)
  for m in (r.json().get('markets',[]) if r.ok else []):res[m['ticker']]=m.get('result')
F['res']=F.market.map(T).map(res);print('results known for',sum(v in('yes','no') for v in res.values()),'of',len(res))
a=F[F.new&(F.qty>=1)].copy();up=a.side.astype(str).str.upper().eq('YES');a['won']=np.where(a.res.isin(['yes','no']),(a.res.eq('yes')==up).astype(float),np.nan);a['f']=a.won-a.price-fee(a.price);a['q']=a.qty.clip(upper=20)
def boot(d,c,eq=False):
  d=d[d[c].notna()];q=np.ones(len(d)) if eq else d.q.values;A=pd.DataFrame(dict(m=d.market.values,x=q*d[c].values,w=q)).groupby('m').sum().values;i=np.random.default_rng(1).integers(0,len(A),(3000,len(A)));z=100*A[i,0].sum(1)/A[i,1].sum(1);return '%4d buys %+.1fc a share (%.1f to %.1f)'%(len(d),100*A[:,0].sum()/A[:,1].sum(),np.quantile(z,.05),np.quantile(z,.95))
k=a[a.won.notna()];print('held to the real result:',boot(k,'f'),'| same bets by 5-min price:',boot(k,'gain'));mid=a.ts.median()
g=a[a.grp!='weather'];print('games only, first half of night',boot(g[g.ts<mid],'gain'),'| second half',boot(g[g.ts>=mid],'gain'));print('1 share each:',boot(g,'gain',True))
for s in(30,60,900):g=g.assign(z=[later(m,t,s) for m,t in zip(g.market,g.ts)]);u=g.side.astype(str).str.upper().eq('YES');g['zz']=np.where(u,g.z,1-g.z)-g.price-fee(g.price);print('value',s,'s later',boot(g,'zz'))
al=F[F.new];print('of',len(al),'cheap prices seen,',len(a),'still had 1+ share at the second request (%.0f%%)'%(100*len(a)/len(al)));per=g.groupby('market').size();print('per game: middle',per.median(),'most',per.max())
