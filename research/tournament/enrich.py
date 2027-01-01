import pickle,re,sys,difflib,numpy as np,pandas as pd,warnings;from math import log;from scipy.stats import norm;warnings.filterwarnings('ignore')
CR='/home/claude/cr/';OUT=CR+'tour/';lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)))
Z=pickle.load(open(OUT+'spot.pkl','rb'));T0=1794528000;N=(1798770000-T0)//60+1
def series(c):
  a=np.full((N,7),np.nan)
  for r in Z['spot'][c]:
    i=(r[0]-T0)//60
    if 0<=i<N:a[i]=r[1:]
  d=pd.DataFrame(a,columns='o h l c v n b'.split());d.c=d.c.ffill();r=np.log(d.c).diff();f=pd.DataFrame(index=d.index);R=lambda w:r.rolling(w,min_periods=w//2)
  f['px']=d.c
  for w in(10,30,120,1440):f[f'rv{w}']=R(w).std()
  f['vr_s']=np.log(f.rv10/f.rv120);f['vr_l']=np.log(f.rv30/f.rv1440);f['vov']=np.log(f.rv30).rolling(240,min_periods=60).std()
  for w in(1,5,15,60,240,1440):f[f'm{w}']=(np.log(d.c)-np.log(d.c).shift(w))/(f.rv120*np.sqrt(w))
  f['ac']=r.rolling(60,min_periods=30).corr(r.shift(1));f['skew']=r.rolling(240,min_periods=100).skew();f['jump']=r.abs().rolling(15).max()/f.rv120
  for w in(1,5,15,60):f[f'buy{w}']=d.b.rolling(w).sum()/d.v.rolling(w).sum()
  base=d.v.rolling(1440,min_periods=300).mean();f['vs1']=np.log(d.v/base+.01);f['vs5']=np.log(d.v.rolling(5).mean()/base+.01);f['vs60']=np.log(d.v.rolling(60).mean()/base+.01)
  f['size']=np.log((d.v.rolling(5).sum()/d.n.rolling(5).sum())/(d.v.rolling(1440,min_periods=300).sum()/d.n.rolling(1440,min_periods=300).sum()))
  for w in(60,1440):hh,ll=d.h.rolling(w,min_periods=30).max(),d.l.rolling(w,min_periods=30).min();f[f'pos{w}']=(d.c-ll)/(hh-ll)
  f['hlr']=np.log((d.h-d.l).rolling(5).mean()/d.c/f.rv120)
  return f.replace([np.inf,-np.inf],np.nan)
CO='BTC ETH SOL XRP DOGE BNB HYPE ZEC NEAR'.split();F={c:series(c) for c in CO+['PAXG','EUR'] if Z['spot'].get(c)};print({c:int(f.px.notna().sum()) for c,f in F.items()},flush=True)
def step(L,t,lag=0):
  a=np.array(L,dtype=float)
  if not len(a):return np.full(len(t),np.nan)
  i=np.searchsorted(a[:,0]+lag,t,'right')-1;return np.where(i>=0,a[np.clip(i,0,None),1],np.nan)
def slow(t,c):
  o={};k='BTC' if c!='ETH' else 'ETH';o['dvol']=step(Z['dvol'][k],t,3600);o['dvol_d']=o['dvol']-step(Z['dvol'][k],t-86400,3600);o['fng']=step(Z['fng'],t);o['fund']=step(Z['fund'].get(c,[]) or Z['fund']['BTC'],t);return o
at=lambda t:np.clip(((t-T0)//60-1).astype(int),0,N-1)      # the last minute that had fully finished
def clock(D,t):
  e=(t-5*3600)%86400/60;D['to_open']=e-570;D['hr']=e/60;D['news830']=np.minimum(np.abs(e-510),60);D['fed14']=np.minimum(np.abs(e-840),60);D['minute']=e%60;D['weekend']=(((t-5*3600)//86400+4)%7>=5).astype(int)
def others(D,i,me=None):
  for c in('BTC','ETH','PAXG','EUR'):
    if c in F and c!=me:
      for k in('m1','m5','m15','vr_s'):D[f'{c}_{k}']=F[c][k].values[i]
def coins():
  D=pd.read_pickle(OUT+'coins.pkl').reset_index(drop=True);E=pickle.load(open(CR+'model/coins.pkl','rb'))[1];end=E[D.grp.values];t=end-60*D.left.values;i=at(t);i0=at(end-900);P=[]
  for a,c in enumerate(CO):
    m=(D.cat==a).values
    if c not in F or not m.any():continue
    f=F[c];X=f.drop(columns=['px']).iloc[i[m]].reset_index(drop=True);X.index=D.index[m];mv=np.log(f.px.values[i[m]]/f.px.values[i0[m]]);X['move']=mv/f.rv120.values[i[m]]
    for w in(30,120):X[f'z{w}']=np.clip(mv/(f[f'rv{w}'].values[i[m]]*np.sqrt(D.left.values[m])),-6,6)
    X['fair']=lg(norm.cdf(X.z120));X['fairgap']=X.fair-D.L.values[m];X['implied']=np.log(np.abs(mv)/np.abs(norm.ppf(np.clip((D.bid+D.ask).values[m]/2,.02,.98))+1e-9)/np.sqrt(D.left.values[m])/f.rv120.values[i[m]]+1e-3)
    s=slow(t[m],c)
    for k,v in s.items():X[k]=v
    X['iv_rv']=np.log(X.dvol/100/np.sqrt(525600)/f.rv1440.values[i[m]]);p0=f.px.values[i0[m]];d=10**np.floor(np.log10(p0));X['round']=np.abs(p0/(d/10)-np.round(p0/(d/10)));P.append(X)
  D=D.join(pd.concat(P));others(D,i);clock(D,t);D.to_pickle(OUT+'coins2.pkl');print('coins',D.shape,'corr fair/price',round(D.fair.corr(D.L),3),flush=True)
def fin():
  D=pd.read_pickle(OUT+'fin.pkl').reset_index(drop=True);E=pickle.load(open(CR+'model/fin.pkl','rb'))[1];t=E[D.grp.values]-60*D.left.values;i=at(t);others(D,i);D['BTC_rv']=F['BTC'].vr_l.values[i];D['PAXG_rv']=F['PAXG'].vr_l.values[i];clock(D,t);s=slow(t,'BTC');D['dvol'],D['fng']=s['dvol'],s['fng']
  D.to_pickle(OUT+'fin2.pkl');print('fin',D.shape,flush=True)
def hourly():
  M=pickle.load(open(CR+'ghH/markets_H.pkl','rb'));S=sorted(M);K={r[0]:r[5] for v in M.values() for r in v};D=pd.read_pickle(OUT+'hourly.pkl').reset_index(drop=True);D['K']=pd.to_numeric(D.key.map(K),errors='coerce');t=(D.t*60).values;i=at(t);D['zk']=np.nan;D['fairgap']=np.nan
  C5=pickle.load(open(CR+'model/coins.pkl','rb'));bas={}
  for a,c in enumerate(CO):
    if c in F:k=C5[4][a];j=at(C5[1]-900);b=pd.Series(k/F[c].px.values[j]).rolling(4,min_periods=1).median();bas[c]=(C5[1],b.ffill().values)
  cols=[c for c in F['BTC'].columns if c!='px'];X=pd.DataFrame(np.nan,index=D.index,columns=cols);ty=np.array(S)[D.cat.values];left=D.left.values
  for c in CO:
    m=np.array([bool(re.match(f'KX{c}(D|H|E|)$',x)) for x in S])[D.cat.values]
    if c not in F or not m.any():continue
    f=F[c];X.loc[m]=f[cols].values[i[m]];b=bas[c][1][np.clip(np.searchsorted(bas[c][0],t[m]),0,len(bas[c][0])-1)];z=np.log(f.px.values[i[m]]*b/D.K.values[m])/(f.rv120.values[i[m]]*np.sqrt(left[m]));D.loc[m,'zk']=np.clip(z,-6,6)
    above=np.array([x.endswith('D') for x in ty[m]]);D.loc[m,'fairgap']=np.where(above,lg(norm.cdf(z))-D.L.values[m],np.nan)
  D=D.join(X,rsuffix='_s');others(D,i);clock(D,t);s=slow(t,'BTC');D['dvol'],D['fng']=s['dvol'],s['fng'];D=D.drop(columns=['K']);D.to_pickle(OUT+'hourly2.pkl');print('hourly',D.shape,D.fairgap.notna().mean().round(2),flush=True)
if __name__=='__main__':
  for f in sys.argv[1:]:globals()[f]()
