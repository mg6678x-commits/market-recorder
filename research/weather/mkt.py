import pandas as pd,numpy as np,math,glob
from fit import R,F,P,fit
import lightgbm as lgb
from datetime import timedelta
FS=F['F + live airport readings vs forecast'];Phi=np.vectorize(lambda z:.5*(1+math.erf(z/2**.5)))
D='/home/claude/mg6678x-commits/tennis-bot/data/weather/'
Q=pd.concat([pd.read_csv(f,low_memory=False) for f in sorted(glob.glob(D+'prices_*.csv'))]);Q['ts']=pd.to_datetime(Q.ts,utc=True,format='ISO8601')
for c in('lo','hi','bid','ask'):Q[c]=pd.to_numeric(Q[c],errors='coerce')
rows=[];cal=[]
for (w,k),G in R.groupby(['when','kind']):
  # out-of-sample misses to learn how unsure to be
  tr=G[G.date<'2026-12-27'];cut=tr.date.max()-pd.Timedelta(days=120)
  oos=[]
  for a in range(4):
    lo,hi=cut+pd.Timedelta(days=30*a),cut+pd.Timedelta(days=30*a+30);te=tr[(tr.date>=lo)&(tr.date<hi)]
    oos.append(te.assign(p=te.nbm+fit(tr[tr.date<lo-pd.Timedelta(days=2)],FS)(te)))
  oos=pd.concat(oos);oos['ae']=(oos.y-oos.p).abs()
  sdm=lgb.train({**P,'num_leaves':6,'min_data_in_leaf':120},lgb.Dataset(oos[FS],oos.ae),80);k0=((oos.y-oos.p)/(1.25*np.clip(sdm.predict(oos[FS]),.7,None))).std()
  h=oos.iloc[len(oos)//2:];cal.append((w,k,round(k0,2)))
  te=G[G.date.isin(pd.to_datetime(['2026-12-29','2026-12-30']))];te=te.assign(p=te.nbm+fit(tr,FS)(te),sd=1.25*np.clip(sdm.predict(te[FS]),.7,None)*max(k0,1))
  for r in te.itertuples():
    at=(r.date-timedelta(hours=2) if w=='eve' else r.date+timedelta(hours=13)).tz_localize('UTC')
    q=Q[(Q.station==r.st)&(Q.kind==k)&(Q.date==str(r.date.date()))&(Q.ts<=at+timedelta(minutes=20))&(Q.ts>at-timedelta(minutes=25))].sort_values('ts').drop_duplicates('market',keep='last')
    if len(q)<4:continue
    for m in q.itertuples():
      f=lambda mu,sd:(1 if m.hi>900 else float(Phi((m.hi+.5-mu)/sd)))-(0 if m.lo<-900 else float(Phi((m.lo-.5-mu)/sd)))
      rows.append(dict(lo=m.lo,hi=m.hi,when=w,kind=k,ev=m.event,y=int(m.lo<=r.y<=m.hi),ours=f(r.p,r.sd),raw=f(r.nbm,max(r.xnd,1)),bid=m.bid,ask=m.ask,act=r.y,pred=r.p,nbm=r.nbm,sd=r.sd))
print('spread check (1.0 = honest)',cal)
Z=pd.DataFrame(rows);Z['mid']=(Z.bid.fillna(0)+Z.ask.fillna(1))/2;Z['mk']=Z.mid/Z.groupby(['when','ev']).mid.transform('sum');Z['mix']=(Z.ours+Z.mk)/2
def ll(p,y):p=np.clip(p,.005,.995);return -(y*np.log(p)+(1-y)*np.log(1-p)).mean()
for (w,k),g in list(Z.groupby(['when','kind']))+[(('ALL',''),Z)]:
  e=g.drop_duplicates('ev');print(w,k,'events',g.groupby(['when','ev']).ngroups,'| Brier raw %.4f ours %.4f market %.4f half/half %.4f'%tuple(((g[c]-g.y)**2).mean() for c in('raw','ours','mk','mix')),'| avg miss official %.2f ours %.2f'%((e.act-e.nbm).abs().mean(),(e.act-e.pred).abs().mean()))
for th in(.05,.08,.12):
  o=[]
  for r in Z.itertuples():
    for pr,px,win in((r.ours,r.ask,r.y),(1-r.ours,1-r.bid,1-r.y)):
      if px==px and .03<px<.97 and pr-px-.0695*px*(1-px)>=th:o.append((win-px-.0695*px*(1-px))/px)
  print('edge>=',th,'bets',len(o),'won',sum(x>0 for x in o),'ROI %.0f%% +- %.0f'%(100*np.mean(o),100*np.std(o)/len(o)**.5) if o else '')
Z.to_pickle('mkt.pkl')
