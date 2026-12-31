import numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
D=pd.read_pickle('pm.pkl');D['w']=D.end;ws=np.sort(D.w.unique());c1,c2=ws[int(len(ws)*.5)],ws[int(len(ws)*.62)]
D['sz']=np.sign(D.z)*np.sqrt(D.z.abs());cols=['cid','seconds_left','L','z','sz','r4','r10','r30','r60','m10','spread','bz','br10','bid_depth','ask_depth'];fee=lambda p:.0695*p*(1-p);sg=lambda x:1/(1+np.exp(-np.clip(x,-9,9)))
tr,va,te=D[D.w<c1-600],D[(D.w>=c1)&(D.w<c2-600)],D[D.w>=c2];print(len(tr),len(va),len(te),pd.to_datetime([c1,c2,ws[-1]],unit='s'))
P=dict(objective='binary',learning_rate=.03,num_leaves=15,min_data_in_leaf=3000,feature_fraction=.6,bagging_fraction=.3,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=2,seed=1)
ds=lambda d,r=None:lgb.Dataset(d[cols],d.won,init_score=d.L.values,reference=r)
a=ds(tr);m=lgb.train(P,a,500,[ds(va,a)],callbacks=[lgb.early_stopping(40,verbose=False)]);ll=lambda y,p:-np.mean(y*np.log(p)+(1-y)*np.log(1-p))
for n,d in(('choose',va),('TEST',te)):d['p']=sg(d.L+m.predict(d[cols],raw_score=True));print(n,'log loss price %.4f model %.4f'%(ll(d.won,sg(d.L)),ll(d.won,d.p)),'trees',m.best_iteration)
def rng(b):
  a=b.groupby('w').roi.agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(a),(1000,len(a)));q=a[i,0].sum(1)/a[i,1].sum(1);return 100*np.quantile(q,.05),100*np.quantile(q,.95)
def bets(d,thr,p='p',f=None):
  ey=d[p]-d.a-fee(d.a);en=d.b-d[p]-fee(1-d.b);s=ey>=en;b=d.assign(s=s,e=np.where(s,ey,en));b=b[b.e>thr]
  if f is not None:b=b[f(b)]
  b=b.sort_values('time').drop_duplicates(['coin','slug']);see=np.where(b.s,b.a,1-b.b);c=np.where(b.s,b.a2,1-b.b2);b=b.assign(see=see,c=c);b=b[(b.c<=b.see+.0101)&(b.c>0)&(b.c<1)]
  won=np.where(b.s,b.won,1-b.won);return b.assign(roi=(won-b.c-fee(b.c))/b.c,win=won)
def show(p,thrs):
  for t in thrs:
    o=[]
    for n,d in(('choose',va),('TEST',te)):
      b=bets(d,t,p);o.append('%s %4d avg %.2f won %.0f%% roi %+.1f (%.0f to %.0f)'%((n,len(b),b.c.mean(),100*b.win.mean(),100*b.roi.mean())+rng(b)) if len(b)>25 else n+' few')
    print(' edge >%.2f'%t,' | '.join(o))
print('model');show('p',(0,.02,.04,.06,.08,.1))
b=bets(te,.02);print(b.groupby('coin').roi.agg(['size','mean']).round(3).T.to_string())
# fair value from the coin's own price alone
from math import erf
import statistics
X=tr[['z']].assign(y=tr.won);k=np.linspace(-4,4,33);fv=lambda d:np.interp(d.z,F.c,F.p)
q=pd.qcut(X.z,40);F=X.groupby(q).agg(c=('z','median'),p=('y','mean'));
for d in(va,te):d['fv']=fv(d)
print('fair value from coin price only');show('fv',(.02,.05,.08,.12))
print(pd.Series(m.feature_importance('gain'),cols).sort_values(ascending=False).pipe(lambda s:(s/s.sum()).round(3)).head(8).to_dict())
# how late is the market? change in mid over the next 10/30 s explained by the coin's last move
for coin,g in D[D.seconds_left.between(40,280)].groupby('coin'):
  f=((g.bf10+g.af10)/2-g.mid);ok=f.notna()&g.r4.notna();big=ok&(g.r4.abs()>2);print(coin,'after a sharp 4s move: market moves another %+.3f in 10 s (n=%d); spread %.2f'%((np.sign(g.r4)*f)[big].mean(),big.sum(),g.spread[big].mean()))
