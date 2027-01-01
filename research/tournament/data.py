"""Builds one table per arena: y = YES won, bid/ask when we look, L = logit of the price, features, day, grp (event), key (market)."""
import pickle,json,re,sys,numpy as np,pandas as pd,warnings;warnings.filterwarnings('ignore')
lg=lambda p:np.log(np.clip(p,.005,.995)/(1-np.clip(p,.005,.995)));CR='/home/claude/cr/';OUT=CR+'tour/'
def fifteen(n):
  D=pd.read_pickle(f'{CR}model/{n}_D.pkl');T,E,X,W,K=pickle.load(open(f'{CR}model/{n}.pkl','rb'));a,w,t=D.a.astype(int).values,D.w.astype(int).values,(15-D.left).astype(int).values
  u=np.minimum(t+1,14);ok=t<14;D['nlo']=np.where(ok,X[a,w,u,2],np.nan);D['nhi']=np.where(ok,X[a,w,u,3],np.nan)
  D['grp']=w;D['key']=a*100000+w;D['xb'],D['xa']=D.n3b,D.n3a;D['cat']=a;D['t']=-D.left
  return D.drop(columns=['w','a','n1b','n1a','n3b','n3a'])
def hourly():
  M=pickle.load(open(CR+'ghH/markets_H.pkl','rb'));RAW=pickle.load(open(CR+'ghH/raw_H.pkl','rb'));ends={};R=[]
  for s,rows in M.items():
    for r in rows:ends[r[1]]=max(ends.get(r[1],0),r[3])
  S={s:i for i,s in enumerate(sorted(M))}
  for s,rows in M.items():
    for tk,ev,o,c,won,k,v in rows:
      q=RAW.get(tk)
      if q is None:continue
      e=ends[ev];T=q[:,0]
      for left in(50,40,30,20,15,10,6,4,2):
        tt=e-60*left
        if tt>=c-30:continue
        i=np.searchsorted(T,tt+1,'right')-1
        if i<0 or tt-T[i]>300:continue
        b,a=q[i,1],q[i,2]
        if not(.03<(a+b)/2<.97) or a-b>.06 or b<=0 or a>=1:continue
        at=lambda m:(lambda j:(q[j,1]+q[j,2])/2 if j>=0 else np.nan)(np.searchsorted(T,tt-60*m+1,'right')-1)
        j=np.searchsorted(T,tt+300+1,'right')-1;n=q[i+1:i+2];nx=len(n) and n[0,0]<=tt+61 and n[0,0]<c-1
        w=q[max(0,i-9):i+1];R.append((S[s],e,ev,tk,left,b,a,won,at(1),at(5),at(15),np.nansum(q[i:i+1,9]),np.nansum(w[:,9]),np.nanmax(w[:,2])-np.nanmin(w[:,1]),n[0,7] if nx else np.nan,n[0,8] if nx else np.nan,q[j,1] if tt+300<c-30 else np.nan,q[j,2] if tt+300<c-30 else np.nan))
  D=pd.DataFrame(R,columns='cat end grp key left bid ask y m1 m5 m15 v v10 rng nlo nhi xb xa'.split());D['L']=lg((D.bid+D.ask)/2)
  for k in(1,5,15):D[f'd{k}']=D.L-lg(D[f'm{k}'])
  D['spread']=D.ask-D.bid;D['lv'],D['lv10']=np.log1p(D.v),np.log1p(D.v10);g=D.groupby(['grp','left']);D['n']=g.y.transform('size');D['rank']=g.L.rank(pct=True);D['msum']=((D.bid+D.ask)/2).groupby([D.grp,D.left]).transform('sum');D['gd5']=g.d5.transform('mean')
  D['hr']=((D.end-5*3600)%86400)/3600;D['day']=(D.end-5*3600)//86400;D['dow']=D.day%7;D['t']=D.end/60-D.left
  return D.drop(columns=['end','m1','m5','m15','v','v10'])
def allmk():
  q=pd.read_csv('/home/claude/market-recorder/research/kalshi_scan/quotes.csv.gz');A=json.load(open('/home/claude/market-recorder/research/kalshi_scan/active.json'))
  for c in('bid','ask'):q[c]=pd.to_numeric(q[c],errors='coerce')
  q=q[(q.snap<1798761600)&(q.snap>1795300000)].dropna(subset=['bid','ask']).drop_duplicates(['ticker','hours']);q['m']=(q.bid+q.ask)/2;q=q[(q.bid>0)&(q.ask<1)&(q.ask-q.bid<=.10)&q.m.between(.03,.97)]
  q=q[~q.series.str.contains('15M')];q['L']=lg(q.m);p=q[q.hours==24].set_index('ticker').L;q['mom']=np.where(q.hours==4,q.L-q.ticker.map(p),np.nan)
  q['spread']=q.ask-q.bid;g=q.groupby(['event','hours']);q['n']=g.m.transform('size');q['msum']=g.m.transform('sum');q['rank']=g.L.rank(pct=True);q['mx']=g.L.transform('max')-q.L
  q['cat']=q.series.map(lambda s:A.get(s,[0,0,'?'])[2]).astype('category').cat.codes;q['ser']=q.series.astype('category').cat.codes
  for k,r in dict(total='TOTAL',spr='SPREAD',game='GAME|MATCH|FIGHT',temp='HIGH|LOW',first='1H|FIRST|1Q',wom='WTA|WNBA|ITFW|NCAAW').items():q['is_'+k]=q.series.str.contains(r).astype(int)
  q['hr']=((q.snap-5*3600)%86400)/3600;q['day']=(q.snap-5*3600)//86400;q['dow']=q.day%7;q['t']=q.snap/60
  return q.rename(columns=dict(won='y',event='grp',ticker='key')).assign(nlo=np.nan,nhi=np.nan,xb=np.nan,xa=np.nan).drop(columns=['snap','m','series'])
def tennis():
  sys.path.insert(0,'/home/claude/fav');M=pd.read_pickle('/home/claude/fav/m.pkl');C=pickle.load(open('/home/claude/fav/c.pkl','rb'));print(type(M),getattr(M,'shape',len(M)),type(C),len(C));return M,C
if __name__=='__main__':
  for n in('coins','fin'):
    D=fifteen(n);D.to_pickle(OUT+n+'.pkl');print(n,D.shape,'fills below bid',(D.nlo<D.bid-.0005).mean().round(3),flush=True)
  D=allmk();D.to_pickle(OUT+'all.pkl');print('all',D.shape,D.day.nunique(),D.grp.nunique(),D.hours.value_counts().to_dict(),flush=True)
  D=hourly();D.to_pickle(OUT+'hourly.pkl');print('hourly',D.shape,D.day.nunique(),D.grp.nunique(),flush=True)
