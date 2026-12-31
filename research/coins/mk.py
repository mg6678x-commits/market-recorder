"""Post an offer inside the gap on Polymarket US 5-minute coin markets, no fee, hold to the end.
sure fill  = the other side's price later came down to ours (they would have traded with us for certain)
maybe fill = the best bid we sat in front of went away (taken by a seller, or just cancelled: can't tell which)"""
import numpy as np,pandas as pd
D=pd.read_pickle('pm.pkl').sort_values(['coin','time']);cut=np.sort(D.end.unique());cut=cut[len(cut)//2];R=[]
for (coin,slug),g in D.groupby(['coin','slug'],sort=False):
  t=g.seconds_left.values;b=g.b.values;a=g.a.values;y=g.won.values[0];e=g.end.values[0]
  for T in(270,240,210,180,150,120,90,60,40):
    i=np.where(t<=T)[0]
    if not len(i) or t[i[0]]<T-6:continue
    i=i[0]
    if a[i]-b[i]<.0299:continue
    for life in(10,30):
      j=np.where((t<t[i]-1.5)&(t>=t[i]-1.5-life))[0]
      if not len(j):continue
      for side in(1,0):
        bb,aa=(b,a) if side else (1-a,1-b);P=round(bb[i]+.01,4)
        if not .05<P<.95 or aa[j[0]]<=P:continue
        sure=(aa[j]<=P+1e-6).any();maybe=sure or (bb[j]<bb[i]-1e-6).any();mid=(bb[i]+aa[i])/2
        R.append((coin,e,T,life,side,P,aa[i]-bb[i],sure,maybe,(y if side else 1-y),mid,e>=cut))
R=pd.DataFrame(R,columns='coin end T life side P gap sure maybe won mid late'.split());R['roi']=(R.won-R.P)/R.P;R['c']=100*(R.won-R.P);R.to_pickle('mk.pkl')
def s(g):
  if len(g)<40:return 'few'
  a=g.groupby('end').c.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(a),(800,len(a)));q=a[i,0].sum(1)/a[i,1].sum(1);return '%5d fills %+.1fc a share (%.1f to %.1f) halves %+.1f/%+.1f'%(len(g),g.c.mean(),np.quantile(q,.05),np.quantile(q,.95),g[~g.late].c.mean(),g[g.late].c.mean())
for life in(10,30):
  q=R[R.life==life];print('--- offer left up',life,'s: posted',len(q),'| if every offer filled:',s(q));print('sure fills  %.0f%%'%(100*q.sure.mean()),s(q[q.sure]));print('maybe fills %.0f%%'%(100*q.maybe.mean()),s(q[q.maybe]))
q=R[R.life==10]
for c,g in q.groupby('coin'):print(c,'posted',len(g),'gap %.2f'%g.gap.mean(),'| sure %.0f%%'%(100*g.sure.mean()),s(g[g.sure]),'| maybe %.0f%%'%(100*g.maybe.mean()),s(g[g.maybe]))
for k,g in q.groupby(pd.cut(q.P,[0,.2,.4,.6,.8,1])):print(k,'maybe',s(g[g.maybe]))
for k,g in q.groupby('T'):print(k,'maybe',s(g[g.maybe]))
