"""The tournament. Each arena is split by date: learn (first 50%), choose (next 20%), final (last 30%).
Every model and setting is judged on 'choose' only. 'final' is looked at once for the one pick per model, and never used to pick."""
import sys,time,pickle,numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
from sklearn.ensemble import ExtraTreesRegressor,RandomForestRegressor;from sklearn.linear_model import LogisticRegression,Ridge;from sklearn.neural_network import MLPRegressor;from sklearn.preprocessing import QuantileTransformer;from sklearn.pipeline import make_pipeline;from sklearn.neighbors import KNeighborsRegressor
ar=sys.argv[1];OUT='/home/claude/cr/tour/';D=pd.read_pickle(OUT+ar+'2.pkl').reset_index(drop=True);fee=lambda p:.0695*p*(1-p);sg=lambda x:1/(1+np.exp(-np.clip(x,-9,9)));t0=time.time()
D['grp']=D.grp.astype('category').cat.codes;D['key']=D.key.astype('category').cat.codes;D['mid']=(D.bid+D.ask)/2
if 'left' not in D:D['left']=D.hours
X=[c for c in D.columns if c not in('y','bid','ask','day','grp','key','nlo','nhi','xb','xa','t','mid','cat','ser')]+[c for c in('cat','ser') if c in D];D[X]=D[X].astype('float32')
days=np.sort(D.day.unique());c1,c2=days[int(len(days)*.5)],days[int(len(days)*.7)]
TR,VA,TE=(D.day<c1-(0 if ar in('coins','fin','hourly') else 1)).values,((D.day>=c1)&(D.day<c2)).values,(D.day>=c2).values;print(ar,len(D),'rows',len(X),'clues | learn',TR.sum(),'choose',VA.sum(),'final',TE.sum(),'days',(days<c1).sum(),((days>=c1)&(days<c2)).sum(),(days>=c2).sum(),flush=True)
rs=np.random.default_rng(0);r=(D.y-D.mid).values;tr=np.where(TR)[0];small=rs.choice(tr,min(len(tr),60000),False);PRED={}
BASIC=[c for c in X if c in set('L spread d1 d2 d4 d5 d8 d10 d15 mom left t hours hr dow lv lv10 lv3 v3 rng rank n msum gd5 basket gap btc eth cat ser mx age level round vol z1 z2 z3 z4s z16'.split())]
OUTSIDE=[c for c in X if c not in BASIC]
def boost(cols,**k):
  P=dict(objective='binary',learning_rate=.03,num_leaves=31,min_data_in_leaf=max(200,len(tr)//400),feature_fraction=.5,bagging_fraction=.5,bagging_freq=1,lambda_l2=20,verbose=-1,num_threads=2,seed=1);P.update(k);n=int(P.pop('rounds',500));cut=np.sort(D.day[tr].unique());cut=cut[int(len(cut)*.8)]   # early stop inside 'learn'
  a,b=tr[(D.day.values[tr]<cut)],tr[(D.day.values[tr]>=cut)];f=lambda i,ref=None:lgb.Dataset(D[cols].iloc[i],D.y.iloc[i],init_score=D.L.values[i],reference=ref);d=f(a);m=lgb.train(P,d,n,[f(b,d)],callbacks=[lgb.early_stopping(40,verbose=False)]);return sg(D.L.values+m.predict(D[cols],raw_score=True)),m
Q=D[X].copy();med=Q.iloc[small].median();Q=Q.fillna(med).fillna(0);qt=QuantileTransformer(n_quantiles=200,output_distribution='normal').fit(Q.iloc[small]);Q=np.clip(qt.transform(Q),-3,3).astype('float32');print('ready %.0fs'%(time.time()-t0),flush=True)
def go(n,f):
  t=time.time()
  try:PRED[n]=np.clip(f(),.001,.999);l=lambda m:-np.mean(D.y[m]*np.log(PRED[n][m])+(1-D.y[m])*np.log(1-PRED[n][m]));b=lambda m:-np.mean(D.y[m]*np.log(sg(D.L[m]))+(1-D.y[m])*np.log(1-sg(D.L[m])));print('%-28s accuracy gain over price: choose %+.5f final %+.5f  (%.0fs)'%(n,b(VA)-l(VA),b(TE)-l(TE),time.time()-t),flush=True)
  except Exception as e:print(n,'failed',repr(e)[:150],flush=True)
keep={}
def bst(n,c,**k):
  def f():p,m=boost(c,**k);keep[n]=m;return p
  go(n,f)
bst('boost: everything',X);bst('boost: everything, small',X,num_leaves=7,learning_rate=.02);bst('boost: everything, deep',X,num_leaves=127,feature_fraction=.3)
bst('boost: market data only',BASIC);bst('boost: outside data only',OUTSIDE+['L','left'],num_leaves=15)
VOL=[c for c in X if any(k in c for k in('rv','vr_','vov','vol','dvol','jump','iv','rng','sd','tv','implied','hlr','pvol'))]+['L','left'];FLOW=[c for c in X if any(k in c for k in('buy','vs','size','lv','fund','fng'))]+['L','left'];CLOCK=[c for c in X if c in set('hr dow to_open news830 fed14 minute weekend left L'.split())]
for n,c in(('volatility',VOL),('order flow and mood',FLOW),('time and news clock',CLOCK)):
  c=list(dict.fromkeys(c))
  if len(c)>3:bst('boost: '+n,c,num_leaves=15)
go('linear',lambda:D.mid.values+Ridge(alpha=3000).fit(Q[tr],r[tr]).predict(Q))
go('extra trees',lambda:D.mid.values+ExtraTreesRegressor(150,min_samples_leaf=150,max_features=.4,n_jobs=2,random_state=1).fit(Q[small],r[small]).predict(Q))
go('random forest',lambda:D.mid.values+RandomForestRegressor(80,min_samples_leaf=200,max_features=.3,max_samples=.5,n_jobs=2,random_state=1).fit(Q[small],r[small]).predict(Q))
go('neural net',lambda:D.mid.values+np.mean([MLPRegressor(hidden_layer_sizes=(48,24),alpha=3,batch_size=512,learning_rate_init=.001,early_stopping=True,n_iter_no_change=4,max_iter=25,random_state=s).fit(Q[small],r[small]).predict(Q) for s in(1,2)],0))
if PRED:
  A=list(PRED);go('average of all',lambda:np.mean([PRED[a] for a in A],0));go('boost + net average',lambda:np.mean([PRED[a] for a in A if a in('boost: everything','boost: everything, small','neural net','extra trees')],0))
# ---- betting: every setting, both sides
y=D.y.values;bid,ask=D.bid.values,D.ask.values;order=np.lexsort((D.t.values,D.key.values));G=D.grp.values;dv=D.day.values;K=D.key.values;left=D.left.values;hasx=D.xb.notna().mean()>.3;hasf=D.nlo.notna().mean()>.05
def book(sc,part,thr,lo,hi,win,way):
  """sc = our edge on YES before costs (p - mid)."""
  yes=sc>0;c=np.where(yes,ask,1-bid);P=np.where(yes,bid,1-ask);p=np.where(yes,D.mid.values+sc,1-D.mid.values-sc)
  e=p-c-fee(c) if way!='wait' else p-P-.01;m=part&(e>thr)&(c>=lo)&(c<hi)&win
  i=order[m[order]];k=K[i];i=i[np.r_[True,k[1:]!=k[:-1]]] if len(i) else i          # first signal in each market
  if not len(i):return None
  w=np.where(yes[i],y[i],1-y[i]);c=c[i]
  if way=='hold':pl=w-c-fee(c);cost=c
  elif way=='sell soon':s=np.where(yes[i],D.xb.values[i],1-D.xa.values[i]);ok=np.isfinite(s);i,c,s=i[ok],c[ok],s[ok];pl=s-c-fee(c)-fee(s);cost=c
  else:
    lowt=np.where(yes[i],D.nlo.values[i],1-D.nhi.values[i]);ok=lowt<P[i]-.0005;i,w=i[ok],w[ok];cost=P[i];pl=w-cost
  if len(i)<30:return None
  return i,pl/cost,cost
def rate(b,clus,n=400):
  i,roi,c=b;_,g=np.unique(clus[i],return_inverse=True);a=np.bincount(g,roi);k=np.bincount(g);m=roi.mean();se=np.sqrt(((a-m*k)**2).sum())/len(roi);return m,se
al=np.ones(len(D),bool);lm=np.median(left);WIN={'any time':al,'early':left>lm,'late':left<=lm} if len(np.unique(left))>1 else {'any time':al};WAY=['hold']+(['sell soon'] if hasx else [])+(['wait'] if hasf else []);RNG={'any price':(.03,.97),'favorites 60c+':(.6,.97),'middle 35-65c':(.35,.65),'underdogs under 40c':(.05,.4)}
SC={n:p-D.mid.values for n,p in PRED.items()}
def rule(n,f):
  f=np.nan_to_num(np.asarray(f,float));SC['rule: '+n]=f*.001  # placeholder size; rules use sign and their own cut
mom=next((c for c in('d4','d5','mom') if c in D),None);RU={}
if mom:s=np.nanstd(D[mom].values[tr]);RU['follow the move']=D[mom].values/s;RU['fade the move']=-D[mom].values/s
if 'fairgap' in D:s=np.nanstd(D.fairgap.values[tr]);RU['coin math vs price']=D.fairgap.values/s;RU['against coin math']=-D.fairgap.values/s
if 'gap' in D:s=np.nanstd(D.gap.values[tr]);RU['catch up to other coins']=-D.gap.values/s
for c,n in(('elo_gap','team strength vs price'),('line_diff','opening line vs price'),('ex_gap','scoring model vs line'),('line_gap','opening total or spread vs line'),('d_since','more rested player'),('drest','more rested team'),('sb','bet what this type has beaten'),('d_form','recent form'),('dform','recent form')):
  if c in D:s=np.nanstd(D[c].values[tr]);RU[n]=D[c].values/s
if 'vs5' in D:RU['follow the move on big volume']=np.where(D.vs5>1,D[mom],0)/np.nanstd(D[mom].values[tr]);RU['fade big jumps']=np.where(D.jump>4,-np.sign(D.m5)*D.jump,0)/4
if 'buy5' in D:RU['follow coin buyers']=(D.buy5-.5).values/np.nanstd(D.buy5.values[tr]);RU['fade coin buyers']=-RU['follow coin buyers']
RU['favorites']=D.L.values;RU['underdogs']=-D.L.values
rows=[];tested=0
def trial(n,sc,thr,rn,wn,way,isrule):
  global tested
  lo,hi=RNG[rn];s=sc if not isrule else np.where(np.abs(np.nan_to_num(sc))>thr,np.sign(np.nan_to_num(sc))*.5,0.);b=book(s,VA&(s!=0),thr if not isrule else -9,lo,hi,WIN[wn],way);tested+=1
  if b is None or len(b[0])<100:return
  m,se=rate(b,G);md,sd=rate(b,dv);se=max(se,sd);rows.append((n,thr,rn,wn,way,len(b[0]),m,m/se,isrule))
for n,s in SC.items():
  for thr in(0,.01,.02,.03,.05,.08):
    for rn in RNG:
      for wn in WIN:
        for way in WAY:trial(n,s,thr,rn,wn,way,False)
for n,s in RU.items():
  for thr in(.25,.75,1.5,2.5):
    for rn in RNG:
      for wn in WIN:
        for way in WAY:trial(n,s,thr,rn,wn,way,True)
W=pd.DataFrame(rows,columns='model cut price when way bets roi t rule'.split());W['arena']=ar;print('settings tried',tested,'with 100+ bets',len(W),'| profitable on choose',(W.roi>0).mean().round(3),flush=True)
def final(w):
  s=SC.get(w.model) if not w.rule else RU[w.model];s=s if not w.rule else np.where(np.abs(np.nan_to_num(s))>w.cut,np.sign(np.nan_to_num(s))*.5,0.);lo,hi=RNG[w.price];b=book(s,TE&(s!=0),w.cut if not w.rule else -9,lo,hi,WIN[w.when],w.way)
  if b is None:return 0,np.nan,np.nan,np.nan
  m,se=rate(b,G);_,sd=rate(b,dv);se=max(se,sd);return len(b[0]),m,m-1.645*se,m+1.645*se
B=W.sort_values('t',ascending=False).groupby('model').head(1).head(40).copy();F=[final(w) for w in B.itertuples()];B[['n_final','roi_final','lo','hi']]=F;pd.set_option('display.width',230,'display.max_rows',100,'display.max_columns',30)
for c in('roi','roi_final','lo','hi'):B[c]=(100*B[c]).round(1)
B.t=B.t.round(1);print(B.drop(columns=['rule','arena']).to_string(index=False));top=W.sort_values('t',ascending=False).head(30);ff=[final(w) for w in top.itertuples()];tot=sum(f[0] for f in ff if f[0]);print('top 30 settings on choose: avg %.1f%% -> final avg %.1f%%'%(100*np.average(top.roi,weights=top.bets),100*np.nansum([f[0]*f[1] for f in ff if f[0]])/max(1,tot)))
if 'boost: everything' in keep:m=keep['boost: everything'];i=pd.Series(m.feature_importance('gain'),X).sort_values(ascending=False);print('what the best boost leaned on:',(i/i.sum()).head(12).round(3).to_dict())
W.to_pickle(OUT+f'res_{ar}.pkl');B.to_pickle(OUT+f'best_{ar}.pkl');pickle.dump({n:p.astype('float32') for n,p in PRED.items()},open(OUT+f'pred_{ar}.pkl','wb'));print('done %.0fs'%(time.time()-t0),flush=True)
