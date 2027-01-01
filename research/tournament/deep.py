import pickle,numpy as np,pandas as pd
D=pd.read_pickle('coins2.pkl');T,E,X,W,K=pickle.load(open('/home/claude/cr/model/coins.pkl','rb'));fee=lambda p:.0695*p*(1-p)
a,w,t=D.cat.astype(int).values,D.grp.astype(int).values,(15-D.left).astype(int).values;u=np.minimum(t+1,14);D['b1'],D['a1']=np.where(t<14,X[a,w,u,0],np.nan),np.where(t<14,X[a,w,u,1],np.nan)
s0=D.fairgap[D.day<np.sort(D.day.unique())[23]].std();print('1 unit of gap =',round(s0,3),'(log-odds)');D['g']=D.fairgap/s0;days=np.sort(D.day.unique());P={'learn':D.day<days[23],'choose':(D.day>=days[23])&(D.day<days[32]),'final':D.day>=days[32]}
def bets(D,cut,lo=.6,hi=.97,wn=None,sgn=1,nxt=False):
  d=D[(D.g.abs()>cut)];d=d[wn(d)] if wn else d;yes=(d.g*sgn>0).values;c=np.where(yes,d.ask,1-d.bid);m=(c>=lo)&(c<hi);d,yes,c=d[m],yes[m],c[m];d=d.assign(s=yes,c=c).sort_values('left',ascending=False).drop_duplicates('key')
  if nxt:d['c2']=np.where(d.s,d.a1,1-d.b1);d=d[(d.c2<=d.c+.0101)&(d.c2<.99)&(d.c2>.01)];d['c']=d.c2
  w=np.where(d.s,d.y,1-d.y);return d.assign(won=w,roi=(w-d.c-fee(d.c))/d.c)
def s(b):
  if len(b)<15:return '%4d few'%len(b)
  A=b.groupby('grp').roi.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(A),(1500,len(A)));q=A[i,0].sum(1)/A[i,1].sum(1);return '%5d bets avg %.2f won %.1f%% roi %+.1f (%.1f to %.1f)'%(len(b),b.c.mean(),100*b.won.mean(),100*b.roi.mean(),100*np.quantile(q,.05),100*np.quantile(q,.95))
early=lambda d:d.left>8
print('--- the picked rule, every period');[print(k,s(bets(D[m],2.5,wn=early))) for k,m in P.items()];print('all',s(bets(D,2.5,wn=early)))
print('--- same but bought one minute later, 1c limit');[print(k,s(bets(D[m],2.5,wn=early,nxt=True))) for k,m in P.items()]
print('--- neighbours (all dates)')
for cut in(1,1.5,2,2.5,3,4):print(cut,'| fav early',s(bets(D,cut,wn=early)),'| fav late',s(bets(D,cut,wn=lambda d:d.left<=8)))
for cut in(1.5,2.5):print(cut,'| any price early',s(bets(D,cut,.03,.97,early)),'| dogs early',s(bets(D,cut,.05,.4,early)),'| opposite side',s(bets(D,cut,.03,.97,early,-1)))
b=bets(D,2.0,wn=early);print('--- by coin');[print(T[k],s(g)) for k,g in b.groupby('cat')];print('--- by minutes left');[print(k,s(g)) for k,g in b.groupby('left')]
print('--- when does it fire');print(b.groupby(pd.cut(b.hr,[-.1,4,8,12,16,20,24])).roi.agg(['size','mean']).round(3).T.to_string());print(b[['g','z120','z30','L','fair','spread','jump','vr_s','move']].describe().loc[['mean','50%']].round(2).to_string())
