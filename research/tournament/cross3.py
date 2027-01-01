import pickle,re,sys,numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
src=open('cross.py').read();D=pd.read_pickle('hourly2.pkl');S=sorted(pickle.load(open('/home/claude/cr/ghH/markets_H.pkl','rb')));D['type']=np.array(S)[D.cat.values];fee=lambda p:.0695*p*(1-p);sg=lambda x:1/(1+np.exp(-np.clip(x,-9,9)))
D['hour']=(D.t+D.left).round();E=D[D.lv10>0].reset_index(drop=True);g=E.groupby(['grp','left']);M=(E.bid+E.ask)/2;E['n']=g.y.transform('size');E['rank']=g.L.rank(pct=True);E['msum']=M.groupby([E.grp,E.left]).transform('sum');E['gd5']=g.d5.transform('mean')
days=np.sort(E.day.unique());bl=np.array_split(days,6);BASE=[c for c in E if c in set('L spread d1 d5 d15 left hr dow lv lv10 rng rank n msum gd5 cat'.split())];NOSET=[c for c in BASE if c not in('n','rank','msum','gd5')];drop=set('y bid ask day grp key nlo nhi xb xa t type hour p'.split());FULL=[c for c in E if c not in drop]
P=dict(objective='binary',learning_rate=.03,num_leaves=31,min_data_in_leaf=600,feature_fraction=.5,bagging_fraction=.5,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=1)
def cv(X,forward=False):
  p=np.full(len(E),np.nan)
  for j,b in enumerate(bl):
    if forward and j<2:continue
    te=E.day.isin(b).values;tr=np.where(~te if not forward else (E.day<b[0]).values)[0];ud=np.unique(E.day.values[tr]);v=np.random.default_rng(3).choice(ud,len(ud)//5,False);a,c=tr[~np.isin(E.day.values[tr],v)],tr[np.isin(E.day.values[tr],v)];f=lambda i,r=None:lgb.Dataset(E[X].iloc[i],E.y.iloc[i],init_score=E.L.values[i],reference=r);d=f(a);m=lgb.train(P,d,500,[f(c,d)],callbacks=[lgb.early_stopping(40,verbose=False)]);p[te]=sg(E.L.values[te]+m.predict(E.loc[te,X],raw_score=True))
  return p
exec("def bets"+src.split("def bets")[1].split("def s(")[0])
def s(b):
  if len(b)<30:return '%5d few'%len(b)
  def r(w):
    A=b.assign(w=w,x=b.roi*w).groupby('day')[['x','w']].sum().values;i=np.random.default_rng(1).integers(0,len(A),(2000,len(A)));q=A[i,0].sum(1)/A[i,1].sum(1);return 100*(b.roi*w).sum()/w.sum(),100*np.quantile(q,.05),100*np.quantile(q,.95)
  one=1/b.groupby(['hour','type']).roi.transform('size');return '%5d bets won %.1f%% at %.2f roi %+.1f (%.1f to %.1f) | $1 an hour per market type %+.1f (%.1f to %.1f)'%((len(b),100*b.won.mean(),b.c.mean())+r(np.ones(len(b)))+r(one))
for n,X,fw in(('market data, clean',BASE,0),('market data, no ladder clues',NOSET,0),('all clues, clean',FULL,0),('market data, clean, past only',BASE,1),('all clues, past only',FULL,1)):
  E['p']=cv(X,fw);Q=E[E.p.notna()];print('==',n)
  for nm,k in(('underdogs <40c early',dict()),('underdogs early, 2c+ edge',dict(thr=.02)),('middle early',dict(lo=.35,hi=.65)),('favorites early',dict(lo=.6,hi=.97)),('favorites early, 2c+',dict(lo=.6,hi=.97,thr=.02)),('any price, 3c+',dict(lo=.05,hi=.97,thr=.03))):print('  %-27s'%nm,s(bets(Q,**k)))
  if n=='market data, clean':E.to_pickle('hourly_clean.pkl')
