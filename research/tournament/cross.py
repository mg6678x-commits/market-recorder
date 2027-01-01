"""Hourly lead: rebuild the model 6 times, each time hiding a different block of days, and bet only on the hidden days."""
import pickle,re,numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
D=pd.read_pickle('hourly2.pkl').reset_index(drop=True);S=sorted(pickle.load(open('/home/claude/cr/ghH/markets_H.pkl','rb')));D['type']=np.array(S)[D.cat.values];fee=lambda p:.0695*p*(1-p);sg=lambda x:1/(1+np.exp(-np.clip(x,-9,9)))
X=[c for c in D if c in set('L spread d1 d5 d15 left hr dow lv lv10 rng rank n msum gd5 cat'.split())];days=np.sort(D.day.unique());bl=np.array_split(days,6);D['hour']=(D.t+D.left).round();D['p']=np.nan
P=dict(objective='binary',learning_rate=.03,num_leaves=31,min_data_in_leaf=600,feature_fraction=.5,bagging_fraction=.5,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=1)
for b in bl:
  te=D.day.isin(b).values;tr=np.where(~te)[0];ud=np.unique(D.day.values[tr]);v=np.random.default_rng(3).choice(ud,len(ud)//5,False);a,c=tr[~np.isin(D.day.values[tr],v)],tr[np.isin(D.day.values[tr],v)];f=lambda i,r=None:lgb.Dataset(D[X].iloc[i],D.y.iloc[i],init_score=D.L.values[i],reference=r);d=f(a);m=lgb.train(P,d,500,[f(c,d)],callbacks=[lgb.early_stopping(40,verbose=False)]);D.loc[te,'p']=sg(D.L.values[te]+m.predict(D.loc[te,X],raw_score=True))
def bets(D,thr=0,lo=.05,hi=.40,early=True,rule=None):
  m=D.mid if 'mid' in D else (D.bid+D.ask)/2;e=D.p-m if rule is None else rule;yes=(e>0).values;c=np.where(yes,D.ask,1-D.bid);p=np.where(yes,D.p,1-D.p);ok=(c>=lo)&(c<hi)&((D.left>15) if early else (D.left<=15)).values&((p-c-fee(c)>thr) if rule is None else (rule!=0))
  d=D[ok].assign(c=c[ok],s=yes[ok]).sort_values('left',ascending=False).drop_duplicates('key');w=np.where(d.s,d.y,1-d.y);return d.assign(won=w,roi=(w-d.c-fee(d.c))/d.c)
def s(b,cl='day'):
  if len(b)<30:return '%5d few'%len(b)
  A=b.groupby(cl).roi.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(A),(2000,len(A)));q=A[i,0].sum(1)/A[i,1].sum(1);return '%5d bets avg %.2f won %.1f%% roi %+.1f (%.1f to %.1f) hours %d'%(len(b),b.c.mean(),100*b.won.mean(),100*b.roi.mean(),100*np.quantile(q,.05),100*np.quantile(q,.95),b.hour.nunique())
b=bets(D);print('hidden days, all',s(b));[print('block',k,s(b[b.day.isin(x)])) for k,x in enumerate(bl)]
print('by price');[print(k,s(g)) for k,g in b.groupby(pd.cut(b.c,[.05,.1,.15,.2,.3,.4]))]
print('by type');q=b.groupby('type').size().sort_values(ascending=False).index[:22];[print('%-16s'%t,s(b[b.type==t])) for t in q]
print('by side yes/no');[print(k,s(g)) for k,g in b.groupby('s')]
m=(D.bid+D.ask)/2;print('no model, every underdog:',s(bets(D,rule=pd.Series(np.where(m<.5,1,-1),index=D.index))));print('stakes equal to $1 of payout:',round(100*(b.won-b.c-fee(b.c)).sum()/b.c.sum(),1),'%');D.to_pickle('hourly_cv.pkl')
