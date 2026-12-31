"""Polymarket US 5-minute coin markets, 2-second recordings: does the market lag the coin's real price?"""
import glob,numpy as np,pandas as pd,lightgbm as lgb,warnings;warnings.filterwarnings('ignore')
P='/home/claude/btc-recorder/data/';A=[]
for f in sorted(glob.glob(P+'alts/*.csv.gz')):
  d=pd.read_csv(f);
  if 'minutes' in d:d=d[d.minutes==5]
  A.append(d)
A=pd.concat(A);t0=A.time.min();B=[]
for f in sorted(glob.glob(P+'2026-12-*.csv.gz')):
  d=pd.read_csv(f)
  if 'btc' in d and d.time.max()>=t0-86400*0:
    d=d[(d.minutes==5)&(d.time>=t0)].rename(columns={'btc':'price','btc_time':'price_time'});d['coin']='btc';B.append(d.iloc[::2])
c=['time','coin','slug','seconds_left','bid','ask','bid_depth','ask_depth','price','price_time','price_to_beat'];D=pd.concat([A[c]]+[b[c] for b in B])
for k in c:
  if k not in('coin','slug'):D[k]=pd.to_numeric(D[k],errors='coerce')
D=D.sort_values(['coin','time']).reset_index(drop=True);D['end']=(D.time+D.seconds_left).round(-1)
D['lp']=np.log(D.price);O=[]
for coin,g in D.groupby('coin'):
  g=g.reset_index(drop=True);t=g.time.values;x=pd.Series(g.lp.values,index=pd.to_datetime(t,unit='s'))
  s=x[~x.index.duplicated()].resample('10s').last().ffill(limit=6);v=s.diff().rolling(180,min_periods=60).std()/np.sqrt(10);k=v.index.searchsorted(pd.to_datetime(t,unit='s'))-1;g['sig']=v.values[np.clip(k,0,None)]
  look=lambda sec:np.clip(np.searchsorted(t,t-sec,'right')-1,0,None);ahead=lambda sec:np.clip(np.searchsorted(t,t+sec,'left'),0,len(t)-1)
  for q in(4,10,30,60):g['r%d'%q]=(g.lp.values-g.lp.values[look(q)])/(g.sig*np.sqrt(q))
  g['b']=g.bid.fillna(0);g['a']=g.ask.fillna(1);m=((g.b+g.a)/2).values;same=g.slug.values==g.slug.values[look(10)];g['m10']=np.where(same,m-m[look(10)],np.nan)
  j=ahead(2);ok=(g.slug.values[j]==g.slug.values);g['b2']=np.where(ok,g.b.values[j],np.nan);g['a2']=np.where(ok,g.a.values[j],np.nan)
  for q in(10,30):
    j=ahead(q);ok=(g.slug.values[j]==g.slug.values);g['bf%d'%q]=np.where(ok,g.b.values[j],np.nan);g['af%d'%q]=np.where(ok,g.a.values[j],np.nan)
  w=g.groupby('slug').agg(tl=('seconds_left','last'),p=('price','last'),k=('price_to_beat','last'),b=('b','last'),a=('a','last'))
  w=w[w.tl<8];w['won']=np.where(w.b>=.9,1,np.where(w.a<=.1,0,(w.p>=w.k).astype(int)));g['won']=g.slug.map(w.won);O.append(g)
D=pd.concat(O);D['gap']=D.lp-np.log(D.price_to_beat);D['z']=D.gap/(D.sig*np.sqrt(np.maximum(D.seconds_left,4)));D['mid']=(D.a+D.b)/2
L=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)));D['L']=L(D.mid);D['spread']=D.a-D.b
D=D[D.won.notna()&D.z.notna()&D.L.notna()&(D.time-D.price_time<8)&(D.seconds_left.between(10,290))&(D.b>0)&(D.a<1)&(D.a>D.b)]
bt=D[D.coin=='btc'].drop_duplicates('time');bz=pd.Series(bt.z.values,index=bt.time.round().values);bz=bz[~bz.index.duplicated()];D['bz']=D.time.round().map(bz)
br=pd.Series(bt.r10.values,index=bt.time.round().values);br=br[~br.index.duplicated()];D['br10']=D.time.round().map(br)
D['cid']=D.coin.astype('category').cat.codes;print(D.groupby('coin').agg(rows=('z','size'),win=('slug','nunique'),spread=('spread','median'),depth=('ask_depth','median')).round(3).T.to_string())
D.to_pickle('pm.pkl')
