import pandas as pd,numpy as np
from kvs import Z,bets
Z=Z.copy();cut=pd.Timestamp('2026-12-09');A,B=Z[Z.date<cut],Z[Z.date>=cut];print('halves',A.date.nunique(),B.date.nunique())
br=lambda g,w:(((w*g.ours+(1-w)*g.mk)-g.won)**2).mean()
for w in('eve','morn'):
  a,b=A[A.when==w],B[B.when==w];W=np.arange(0,.61,.05);best=min(W,key=lambda x:br(a,x));print(w,'best weight on ours, first half: %.2f | second half odds error blend %.5f market alone %.5f'%(best,br(b,best),br(b,0)), '| second-half best',round(min(W,key=lambda x:br(b,x)),2))
  for n,g in(('first',a),('second',b)):
    g=g.assign(bl=best*g.ours+(1-best)*g.mk)
    for th in(.01,.02,.03):
      t=bets(g,'bl',th);print('   ',n,f'blend edge {th}',len(t),'ROI %.1f%%'%(100*t.r.mean()) if len(t) else '')
print('\nmarket blind spots: buy every contract in a price band at the asking price, after fees')
for w in('eve','morn'):
  for side in('YES','NO'):
    for lo,hi in((.02,.1),(.1,.25),(.25,.4),(.4,.6),(.6,.8),(.8,.92),(.92,.985)):
      r=[]
      for n,g in(('1st',A[A.when==w]),('2nd',B[B.when==w])):
        px=g.ask if side=='YES' else 1-g.bid;won=g.won if side=='YES' else 1-g.won;k=(px>=lo)&(px<hi);px,won=px[k],won[k];x=(won-px-.0695*px*(1-px))/px;r.append((len(x),round(100*x.mean(),1) if len(x) else None,round(100*x.std()/max(len(x),1)**.5,1)))
      print(w,side,f'{lo:.2f}-{hi:.2f}',r)
