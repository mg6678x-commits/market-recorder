import pandas as pd,numpy as np
M=pd.read_pickle('kh_mk.pkl');X=pd.read_pickle('kh_px.pkl').dropna(subset=['ts']);X[['bid','ask']]=X[['bid','ask']].astype(float);H=M.merge(X,on='ticker')
from kvs import Z
N=Z[Z.when=='eve'][['ticker','ev','st','kind','date','lo','hi','won','bid','ask']]
fee=lambda p,t=.0695:t*p*(1-p)
def show(g,n,lo,hi):
  g=g[(g.ask>=lo)&(g.ask<hi)&(g.ask-g.bid<=.06)];x=(g.won-g.ask-fee(g.ask))/g.ask
  if len(x)<2:return
  rng=np.random.default_rng(1);by=[v.values for _,v in x.groupby(g.date)];bs=[np.concatenate([by[i] for i in rng.integers(0,len(by),len(by))]).mean() for _ in range(3000)]
  print(f'{n:34s} {lo:.2f}-{hi:.2f} bets {len(x):4d} avg price {g.ask.mean():.2f} won {100*g.won.mean():.0f}% ROI {100*x.mean():+.1f}% (90% range {100*np.quantile(bs,.05):+.1f} to {100*np.quantile(bs,.95):+.1f})')
print('older sample days',H.date.nunique(),'city-days',H.ev.nunique(),H.date.min().date(),H.date.max().date())
for lo,hi in((.6,.92),(.6,.8),(.8,.92),(.5,.6)):
  show(H,'OLDER May-Nov (never looked at)',lo,hi);show(N,'Nov 16-Dec 30 (where found)',lo,hi)
F=H[(H.ask>=.6)&(H.ask<.92)&(H.ask-H.bid<=.06)];print(F.groupby('kind').apply(lambda g:pd.Series(dict(n=len(g),roi=((g.won-g.ask-fee(g.ask))/g.ask).mean()))));print(F.groupby(F.date.dt.month).apply(lambda g:pd.Series(dict(n=len(g),roi=((g.won-g.ask-fee(g.ask))/g.ask).mean()))))
