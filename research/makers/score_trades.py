import pickle,glob,re,numpy as np,pandas as pd
S=pickle.load(open('series.pkl','rb'));R=[]
for f in glob.glob('t[78].pkl'):
  T,M=pickle.load(open(f,'rb'))
  for t,v in T.items():
    for tk,yp,side,n,at in v:
      m=M.get(tk)
      if not m or m[1] not in('yes','no'):continue
      R.append((t,tk,m[0],tk.split('-')[0],yp,side,n,m[1]=='yes',(m[2]-at)/3600))
D=pd.DataFrame(R,columns=['slice','ticker','event','series','yp','taker','n','yes','hrs']).drop_duplicates()
D['cat']=D.series.map(lambda s:S.get(s,('?',))[0]);D['mf']=D.series.map(lambda s:.0175 if 'maker' in str(S.get(s,('','',))[1]) else 0.)
tk=D.taker=='yes';D['tp']=np.where(tk,D.yp,1-D.yp);D['twon']=np.where(tk,D.yes,~D.yes).astype(int)
D['mp']=1-D.tp;D['mwon']=1-D.twon
D['tr']=(D.twon-D.tp-.07*D.tp*(1-D.tp))/D.tp;D['mr']=(D.mwon-D.mp-D.mf*D.mp*(1-D.mp))/D.mp
D['mc']=D.mwon-D.mp-D.mf*D.mp*(1-D.mp)      # maker profit per contract, $
D['day']=pd.to_datetime(D.slice,unit='s').dt.date
def ci(g,num,den):
  a=g.assign(a=num,b=den).groupby('event')[['a','b']].sum().values;i=np.random.default_rng(1).integers(0,len(a),(600,len(a)));z=a[i,0].sum(1)/a[i,1].sum(1);return np.quantile(z,.05),np.quantile(z,.95)
def tab(gs,who='m'):
  o=[]
  for k,g in gs:
    if len(g)<80 or g.event.nunique()<25:continue
    p,w=g[who+'p'],g[who+'won'];f=(g.mf if who=='m' else .07)*p*(1-p);w_=np.minimum(g.n,2000/p)  # cap giant trades
    pl=(w-p-f);lo,hi=ci(g,pl,p);d=sorted(g.day.unique());h=d[len(d)//2];x,y=g[g.day<h],g[g.day>=h]
    r=lambda q:round(100*((q[who+'won']-q[who+'p']-(q.mf if who=='m' else .07)*q[who+'p']*(1-q[who+'p'])).sum()/q[who+'p'].sum()),1) if len(q) else None
    o.append({'':k,'trades':len(g),'events':g.event.nunique(),'price':round(p.mean(),2),'won':round(100*w.mean(),1),'roi':round(100*pl.sum()/p.sum(),1),'lo':round(100*lo,1),'hi':round(100*hi,1),'half1':r(x),'half2':r(y),'$w':round(100*(pl*w_).sum()/(p*w_).sum(),1)})
  return pd.DataFrame(o).to_string(index=False)
if __name__=='__main__':
  print(len(D),'trades',D.event.nunique(),'events',D.day.min(),D.day.max())
  print('TAKERS');print(tab([('all',D)],'t'));print('MAKERS');print(tab([('all',D)]+list(D.groupby('cat'))))
  b=pd.cut(D.mp,[0,.05,.1,.2,.35,.5,.65,.8,.9,.95,1]).astype(str)
  print(tab(D.groupby(b)));print('by hours to close');print(tab(D.groupby(pd.cut(D.hrs,[-1,.05,.25,1,3,12,48,1e5]).astype(str))))
