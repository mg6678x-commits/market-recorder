import numpy as np,pandas as pd
D=pd.read_pickle('pm.pkl');D=D[D.coin.isin(['doge','zec','bnb','hype'])].sort_values(['coin','time']);cut=np.sort(D.end.unique());cut=cut[len(cut)//2];R=[]
for (coin,slug),g in D.groupby(['coin','slug'],sort=False):
  t=g.seconds_left.values;b=g.b.values;a=g.a.values;y=g.won.values[0];e=g.end.values[0];r=np.nan_to_num(g.r4.values);z=g.z.values;n=len(t)
  next_free={1:0,0:0}
  for i in range(0,n-3):
    if a[i]-b[i]<.0499 or not 20<=t[i]<=285:continue
    for side in(1,0):
      if i<next_free[side]:continue
      bb,aa,rr,zz=(b,a,r,z) if side else (1-a,1-b,-r,-z);P=round(bb[i]+.01,4);mid=(bb[i]+aa[i])/2
      if not .05<P<.95 or rr[i]<-.5:continue
      # keep the offer until the coin moves against us, the gap closes, or 30 s pass; cancelling takes 2 s
      sure=maybe=False;k=i+1;stop=None
      while k<n and t[i]-t[k]<=34:
        if t[i]-t[k]>=1.5:
          if aa[k]<=P+1e-6:sure=maybe=True;break
          if bb[k]<bb[i]-1e-6:maybe=True;break
        if stop is not None and t[stop]-t[k]>=1.5:break
        if stop is None and (rr[k]<-.5 or t[i]-t[k]>30 or bb[k]>P+1e-6):stop=k
        k+=1
      next_free[side]=k+1
      R.append((coin,e,t[i],side,P,aa[i]-bb[i],mid-P,zz[i],sure,maybe,(y if side else 1-y),e>=cut))
R=pd.DataFrame(R,columns='coin end t side P gap edge z sure maybe won late'.split());R['c']=100*(R.won-R.P);R.to_pickle('mk2.pkl')
def s(g):
  if len(g)<60:return 'few'
  a=g.groupby('end').c.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(a),(800,len(a)));q=a[i,0].sum(1)/a[i,1].sum(1);return '%5d %+.1fc (%.1f to %.1f) h %+.1f/%+.1f'%(len(g),g.c.mean(),np.quantile(q,.05),np.quantile(q,.95),g[~g.late].c.mean(),g[g.late].c.mean())
def line(k,g):print(k,'posted',len(g),'| sure %.0f%%'%(100*g.sure.mean()),s(g[g.sure]),'| maybe %.0f%%'%(100*g.maybe.mean()),s(g[g.maybe]))
line('all',R)
for c,g in R.groupby('coin'):line(c,g)
for k,g in R.groupby(pd.cut(R.gap,[0,.06,.08,.1,.15,.2,1])):line(k,g)
for k,g in R.groupby(pd.cut(R.t,[19,60,120,200,290])):line(k,g)
print('sure share among maybe',round(R.sure.sum()/R.maybe.sum(),2));W=R[R.gap>=.0999];line('gap 10c+',W)
for k,g in W.groupby(['coin']):line(k,g)
