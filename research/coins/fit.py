"""Can a model beat the price on 15-minute markets? Learn on the first 55% of days, choose settings on the next 15%,
score once on the last 30%. Buys at the asking price, full fee, held to the end."""
import pickle,sys,numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
name=sys.argv[1];T,E,X,W,K=pickle.load(open(name+'.pkl','rb'));A,N=W.shape
lg=lambda p:np.log(np.clip(p,.003,.997)/(1-np.clip(p,.003,.997)))
bid,ask,lo,hi,vol=[X[...,i] for i in range(5)];mid=(bid+ask)/2;L=lg(mid);L[:,:,0]=0.
ret=np.full((A,N),np.nan);dt=np.diff(E,append=np.nan)
ok=dt==900;ret[:,:-1]=np.where(ok[:-1],K[:,1:]/K[:,:-1]-1,np.nan)     # move during window w (known once w+1 opens)
S=pd.DataFrame(ret.T).rolling(16,min_periods=4).std().values.T
z=ret/np.where(S>0,S,np.nan);sh=lambda a,n:np.concatenate([np.full((A,n),np.nan),a[:,:-n]],1)
rows=[];day=((E-5*3600)//86400).astype(int);hr=((E-5*3600)%86400)/3600
mv=lambda t,n:L[:,:,t]-L[:,:,max(t-n,0)]
for t in range(1,15):
  f={'a':np.repeat(np.arange(A)[:,None],N,1),'left':np.full((A,N),15-t),'L':L[:,:,t],'d1':mv(t,1),'d2':mv(t,2),'d4':mv(t,4),'d8':mv(t,8),
     'spread':ask[:,:,t]-bid[:,:,t],'lv':np.log1p(vol[:,:,t]),'lvr':np.log1p(vol[:,:,t])-np.log1p(np.nanmean(vol[:,:,1:t+1],2)),
     'rng':hi[:,:,t]-lo[:,:,t],'pos':(mid[:,:,t]-lo[:,:,t]),'mx':np.nanmax(L[:,:,1:t+1],2)-L[:,:,t],'mn':L[:,:,t]-np.nanmin(L[:,:,1:t+1],2),
     'z1':sh(z,1),'z2':sh(z,2),'z3':sh(z,3),'z4s':sum(np.nan_to_num(sh(z,i)) for i in(1,2,3,4)),'z16':sum(np.nan_to_num(sh(z,i)) for i in range(1,17)),
     'vol':np.log(sh(S,1)/np.nanmedian(S,1,keepdims=True)),'hr':np.repeat(hr[None],A,0),'dow':np.repeat((day%7)[None],A,0)}
  o=L[:,:,t];avg=np.nanmean(o,0);f['basket']=avg[None]-0*o;f['gap']=o-avg;f['bd1']=np.nanmean(mv(t,1),0)[None]-0*o;f['bd2']=np.nanmean(mv(t,2),0)[None]-0*o
  if name=='coins':
    for j,k in((0,'btc'),(1,'eth')):f[k]=o[j][None]-0*o;f[k+'d1']=mv(t,1)[j][None]-0*o
  f.update(y=W,bid=bid[:,:,t],ask=ask[:,:,t],w=np.repeat(np.arange(N)[None],A,0),day=np.repeat(day[None],A,0))
  if t<14:
    for n,s in((1,'n1'),(3,'n3')):
      u=min(t+n,14);f[s+'b']=bid[:,:,u];f[s+'a']=ask[:,:,u]
  else:
    for s in('n1','n3'):f[s+'b']=f[s+'a']=np.full((A,N),np.nan)
  rows.append(pd.DataFrame({k:np.asarray(v,dtype='float32').ravel() for k,v in f.items()}))
D=pd.concat(rows,ignore_index=True);D=D[D.y.notna()&D.L.notna()&(D.ask-D.bid<=.06)&(D.bid>.02)&(D.ask<.98)]
days=np.sort(D.day.unique());c1,c2=days[int(len(days)*.55)],days[int(len(days)*.70)]
tr,va,te=D[D.day<c1],D[(D.day>=c1)&(D.day<c2)],D[D.day>=c2];cols=[c for c in D.columns if c not in('y','bid','ask','w','day','n1b','n1a','n3b','n3a')]
print(name,len(tr),len(va),len(te),'test days',len(te.day.unique()))
ds=lambda d,ref=None:lgb.Dataset(d[cols],d.y,init_score=d.L.values,categorical_feature=['a'],reference=ref)
P=dict(objective='binary',learning_rate=.03,num_leaves=31,min_data_in_leaf=2000,feature_fraction=.6,bagging_fraction=.5,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=1)
d1=ds(tr);m=lgb.train(P,d1,600,[ds(va,d1)],callbacks=[lgb.early_stopping(50,verbose=False)])
sg=lambda x:1/(1+np.exp(-x));ll=lambda y,p:-np.mean(y*np.log(p)+(1-y)*np.log(1-p))
for n,d in(('choose',va),('test',te)):
  p=sg(d.L.values+m.predict(d[cols],raw_score=True));print(n,'log loss: price %.5f model %.5f'%(ll(d.y,sg(d.L)),ll(d.y,p)),'trees',m.best_iteration)
fee=lambda p:.0695*p*(1-p)
def bets(d,thr):
  p=sg(d.L.values+m.predict(d[cols],raw_score=True));ey=p-d.ask-fee(d.ask);en=(1-p)-(1-d.bid)-fee(1-d.bid)
  s=np.where(ey>=en,1,0);e=np.maximum(ey,en);b=d.assign(e=e,s=s)[e>thr];b=b.sort_values('left',ascending=False).drop_duplicates(['a','w'])  # first signal in each market
  c=np.where(b.s==1,b.ask,1-b.bid);won=np.where(b.s==1,b.y,1-b.y);b=b.assign(cost=c,won=won,roi=(won-c-fee(c))/c,pl=won-c-fee(c));return b
def rng(b):
  a=b.groupby('day').roi.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(a),(1000,len(a)));q=a[i,0].sum(1)/a[i,1].sum(1);return 100*np.quantile(q,.05),100*np.quantile(q,.95)
for thr in(0,.01,.02,.03,.05):
  o=[]
  for n,d in(('choose',va),('TEST',te)):
    b=bets(d,thr);o.append('%s %5d bets avg price %.2f roi %+.1f%% (%.1f to %.1f)'%((n,len(b),b.cost.mean(),100*b.roi.mean())+rng(b)) if len(b)>30 else n+' few')
  print('edge >',thr,' | '.join(o))
imp=pd.Series(m.feature_importance('gain'),cols).sort_values(ascending=False);print((imp/imp.sum()).head(10).round(3).to_dict())
pickle.dump((m,cols),open(name+'_m.pkl','wb'));D.to_pickle(name+'_D.pkl')
