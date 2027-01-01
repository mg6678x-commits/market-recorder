"""Be picky: each month, use only the past to find variables that helped steadily, score every match, bet only the best few."""
import sys,io,contextlib,numpy as np,pandas as pd
with contextlib.redirect_stdout(io.StringIO()):from itf import *
import unicodedata
def norm(s):s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower();return ' '.join(sorted(re.sub(r'[^a-z ]',' ',s).split()))
LV={'M15':1,'M25':2,'W15':1,'W35':2,'W50':3,'W75':4,'W100':5};F['lv']=F.level.map(LV);T=pd.read_pickle('tfeat.pkl');rk=defaultdict(list)
for g,w,l,d,a,b,wa,la in zip(T.tour,T.wk,T.lk,T.d0,T.winner_rank,T.loser_rank,T.winner_age,T.loser_age):
  k='W' if g=='WTA' else 'M';t=d.timestamp();rk[(k,w)].append((t,a,wa));rk[(k,l)].append((t,b,la))
H=defaultdict(list);HH=defaultdict(int);rows={}
for r in F.sort_values('c').itertuples():
  f,d=(r.a,r.b) if r.m>=.5 else (r.b,r.a);o={}
  for s,p in(('fav',f),('dog',d)):
    h=[z for z in H[p] if z[0]<r.c-6*3600];x=np.array([z[1]-z[2] for z in h[-20:]]);w=[z[1] for z in h];k=[z for z in rk.get(('W' if r.wom else 'M',norm(p)),[]) if z[0]<r.c-86400]
    o.update({s+'_days_off':(r.c-h[-1][0])/86400 if h else np.nan,s+'_beats_price':x.mean() if len(x)>4 else np.nan,s+'_consistency':x.std() if len(x)>6 else np.nan,s+'_seen':len(h),s+'_last3d':sum(r.c-z[0]<3.2*86400 for z in h),s+'_last14d':sum(r.c-z[0]<14*86400 for z in h),s+'_streak':(next((i for i,v in enumerate(w[::-1]) if v!=w[-1]),len(w))*(1 if w[-1] else -1)) if w else np.nan,s+'_last_upset':(h[-1][1]-h[-1][2]) if h else np.nan,s+'_level_move':r.lv-np.mean([z[3] for z in h[-6:]]) if h else np.nan,s+'_usual_price':np.mean([z[2] for z in h[-8:]]) if len(h)>2 else np.nan,s+'_rank':k[-1][1] if k else np.nan,s+'_tour_player':int(len(k)>0)})
    lf=[z for z in h[-15:] if z[2]>.7];o[s+'_slips']=1-np.mean([z[1] for z in lf]) if len(lf)>3 else np.nan
  o['h2h']=HH[(f,d)];rows[r.Index]=o;m=max(r.m,1-r.m);H[f].append((r.c,r.w,m,r.lv));H[d].append((r.c,1-r.w,1-m,r.lv));HH[(f,d)]+=2*r.w-1;HH[(d,f)]-=2*r.w-1
N=pd.DataFrame.from_dict(rows,orient='index');G=F.join(N).sort_values('c').reset_index(drop=True);V={}
def bands(c,e):V[c]=pd.cut(G[c],e).astype(object).map(lambda k:'none' if k!=k else str(k))
for s in('fav','dog'):
  bands(s+'_days_off',[-1,2,7,14,30,400]);bands(s+'_last3d',[-1,0,1,2,20]);bands(s+'_last14d',[-1,1,3,6,40]);bands(s+'_streak',[-50,-3,-1,0,1,3,50]);bands(s+'_last_upset',[-1,-.5,-.2,.2,.5,1]);bands(s+'_level_move',[-5,-.5,.5,5]);bands(s+'_slips',[-.1,.1,.25,.4,1]);bands(s+'_seen',[-1,0,5,15,300]);bands(s+'_tour_player',[-1,.5,1]);bands(s+'_beats_price',[-1,-.08,0,.08,1]);bands(s+'_consistency',[0,.35,.42,.48,1]);bands(s+'_usual_price',[0,.35,.5,.65,1]);bands(s+'_rank',[0,300,600,1000,5000])
bands('h2h',[-9,-.5,.5,9]);V['level']=G.level;V['round']=G['round'];V['tour']=G.tour;V['place']=G.place;V['weekday']=G.day.dt.dayofweek.astype(str);V['hour']=(pd.to_datetime(G.c-9*3600,unit='s').dt.hour//4).astype(str)
V=pd.DataFrame(V);G['mo']=G.day.dt.to_period('M').astype(str);pd.concat([G,V.add_prefix('v_')],axis=1).to_pickle('picky.pkl');fee=lambda p:.0695*p*(1-p)
G['res']=G.w-(np.where(G.m>=.5,G.m,1-G.m));months=sorted(G.mo.unique());print(months,len(G))
def learn(P,side,K=120):
  """Effect of each value on the favorite beating the price, shrunk; keep only ones pointing the same way in most months."""
  out={};base=P.res.mean()
  for c in V:
    v=V.loc[P.index,c]
    for k,i in P.groupby(v).groups.items():
      if k=='none' or len(i)<50:continue
      z=P.loc[i];e=z.res.mean()-base;bm=z.groupby('mo').res.agg(['mean','size']);bm=bm[bm['size']>=12]
      if len(bm)<2:continue
      same=((bm['mean']-base)*np.sign(e)>0).mean()
      if same>=(1 if len(bm)<4 else .75):out[(c,k)]=e*len(i)/(len(i)+K)
  return out,base
def run(lo,hi,side):
  O=[]
  for q in months[2:]:
    P=G[(G.mo<q)];P=P[P.px.between(lo,hi)];T_=G[(G.mo==q)&G.px.between(lo,hi)]
    if len(P)<400 or not len(T_):continue
    ef,b=learn(P,side);s=np.full(len(T_),b)
    for (c,k),e in ef.items():s=s+np.where(V.loc[T_.index,c]==k,e*.6,0)
    O.append(T_.assign(s=s*side,nv=len(ef)))
  return pd.concat(O)
def st(g,c):
  a=g.groupby('day')[c].agg(['sum','count']).values;i=np.random.default_rng(1).integers(0,len(a),(2000,len(a)));z=100*a[i,0].sum(1)/a[i,1].sum(1);return f'{len(g):5d} bets {100*g[c].mean():+6.1f}% ({np.quantile(z,.05):+.1f} to {np.quantile(z,.95):+.1f})'
if __name__=='__main__':
  for nm,lo,hi,sd,c in(('favorites -150 to -3000',.6,.97,1,'rf'),('favorites -300 to -900',.75,.90,1,'rf'),('underdogs',.5,.85,-1,'rd')):
    O=run(lo,hi,sd);print('\n',nm);r=O.groupby('mo').s.rank(pct=True,ascending=False)
    for t in(1,.5,.25,.10,.05,.02):z=O[r<=t];print('  top %3d%%'%(100*t),st(z,c),'| months positive %d of %d'%((z.groupby('mo')[c].mean()>0).sum(),z.mo.nunique()))
    w=O[r>.75];print('  worst 25%',st(w,c))
  ef,b=learn(G[G.px.between(.6,.97)],1);e=pd.Series(ef).sort_values();print('\nsteadiest helpers for the favorite (points above the price):');print((100*e.tail(14)[::-1]).round(1).to_string());print('steadiest warnings:');print((100*e.head(10)).round(1).to_string())
