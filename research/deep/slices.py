"""Try every slice and every pair of slices. Found in 'learn', confirmed in 'check', then scored once on 'final'."""
import numpy as np,pandas as pd,itertools
def hunt(F,attrs,cuts,bets=('rf','rd','ra'),mn=(60,30,20),t1=1.65,show=12,name=''):
  """F: one row per match, columns day + bet returns + attrs. cuts=(d1,d2): learn<d1, check<d2, final after."""
  p=np.where(F.day<cuts[0],0,np.where(F.day<cuts[1],1,2));dc=F.day.astype('category').cat.codes.values;S={}
  for a in attrs:
    v=F[a];ok=v.notna()
    for k in pd.unique(v[ok]):
      m=(v==k).values
      if m.sum()>=mn[0]:S[(a,str(k))]=m
  keys=list(S);comb=[(k,) for k in keys]+[(a,b) for a,b in itertools.combinations(keys,2) if a[0]!=b[0]];R=[]
  def stat(m,r):
    i=np.where(m)[0];n=len(i)
    if n<5:return n,np.nan,np.nan
    x=r[i];q=x.mean();g=np.bincount(dc[i],x-q);return n,q,np.sqrt((g**2).sum())/n
  tested=0
  for b in bets:
    if b not in F:continue
    r=F[b].values.astype(float);good=np.isfinite(r);P=[good&(p==j) for j in range(3)]
    for c in comb:
      m=S[c[0]] if len(c)==1 else S[c[0]]&S[c[1]]
      if (m&P[0]).sum()<mn[0]:continue
      tested+=1;n0,q0,s0=stat(m&P[0],r)
      if not(q0>0 and q0/s0>t1):continue
      n1,q1,s1=stat(m&P[1],r);n2,q2,s2=stat(m&P[2],r);R.append((b,' + '.join(f'{x[0]}={x[1]}' for x in c),n0,q0,q0/s0,n1,q1,n2,q2,s2))
  R=pd.DataFrame(R,columns='bet slice n_learn learn t n_check check n_final final se'.split());print(f'\n### {name}: tested {tested}, looked good in learn {len(R)} (luck alone ~{tested*.05:.0f})')
  if not len(R):return R
  ok=R[(R.n_check>=mn[1])&(R.check>0)];w=lambda d,c,n:100*np.average(d[c],weights=d[n]) if len(d) and d[n].sum() else np.nan
  f=R[R.n_final>=mn[2]];g=ok[ok.n_final>=mn[2]];print('all that looked good -> check %+.1f%%, final %+.1f%%  | also good in check: %d -> final %+.1f%%, %d%% of them positive'%(w(R[R.n_check>0],'check','n_check'),w(f,'final','n_final'),len(ok),w(g,'final','n_final'),100*(g.final>0).mean() if len(g) else 0))
  o=g.copy();o['all_roi']=(o.learn*o.n_learn+o.check*o.n_check+o.final*o.n_final)/(o.n_learn+o.n_check+o.n_final);o['n']=o.n_learn+o.n_check+o.n_final;o['lo']=o.final-1.645*o.se
  for c in('learn','check','final','all_roi','lo'):o[c]=(100*o[c]).round(1)
  o=o[o.final>0].sort_values('t',ascending=False);o.t=o.t.round(1);print('held up in all three (best first):');print(o[['bet','slice','n','learn','check','final','lo','all_roi']].head(show).to_string(index=False));return R
