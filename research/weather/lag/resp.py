import pandas as pd,numpy as np,pickle,bisect
P=pd.read_pickle('pus2.pkl').sort_values('t');R=pickle.load(open('ktr.pkl','rb'));U={k:(g.t.values,g.bid.values,g.ask.values) for k,g in P.groupby('ticker')}
fee=lambda p:.0695*p*(1-p);J=[];span=0
for k,v in R.items():
  if len(v)<20 or k not in U:continue
  d=pd.DataFrame(v,columns=['ts','p','n','side']);d['t']=pd.to_datetime(d.ts,utc=True,format='ISO8601').astype('datetime64[us, UTC]').astype('int64')/1e6;d['p']=d.p.astype(float);d=d.sort_values('t');t,p=d.t.values,d.p.values;last=0
  for i in range(5,len(t)):
    a=bisect.bisect_left(t,t[i]-600);w=p[a:i]
    if len(w)<3 or t[i]-last<600:continue
    b=np.median(w[-7:]);j=p[i]-b
    if abs(j)>=.05 and .04<b<.96 and i+1<len(t) and t[i+1]-t[i]<60 and np.sign(p[i+1]-b)==np.sign(j) and abs(p[i+1]-b)>=.04:   # two trades in a row at the new price
      T=t[i+1];last=T;f=bisect.bisect_left(t,T+600);aft=np.median(p[i+1:max(f,i+2)]);J.append((k,T,b,p[i+1],aft))
J=pd.DataFrame(J,columns=['k','T','old','new','after10']);J['size']=J.new-J.old;print('Kalshi jumps of 5c+',len(J),'markets',J.k.nunique(),'| still there 10 min later (share of jump kept)',round(((J.after10-J.old)/J['size']).median(),2))
rows=[]
for r in J.itertuples():
  t,b,a=U[r.k];i=bisect.bisect_left(t,r.T-20)-1   # last look before the jump
  if i<0 or r.T-t[i]>700 or b[i]!=b[i] or a[i]!=a[i]:continue
  m0=(b[i]+a[i])/2;g=r.new-m0
  for j in range(max(0,i-3),min(len(t),i+6)):
    if b[j]!=b[j] or a[j]!=a[j]:continue
    rows.append((r.k,r.T,t[j]-r.T,((b[j]+a[j])/2-m0)*np.sign(r.size if False else (r.new-r.old)),abs(r.new-r.old),b[j],a[j],r.new,r.after10,np.sign(r.new-r.old),j==i,abs(m0-r.old)))
X=pd.DataFrame(rows,columns=['k','T','o','mv','sz','b','a','new','aft','d','base','gap0']);X=X[X.gap0<=.06]
print('jumps with a usable US price before and after',X.groupby(['k','T']).ngroups)
X['bin']=pd.cut(X.o,[-1000,-300,-20,0,15,30,60,120,180,300,600,1200]);g=X.groupby('bin',observed=True).apply(lambda z:pd.Series(dict(n=len(z),moved=100*z.mv.sum()/z.sz.sum(),se=100*((z.mv-z.mv.sum()/z.sz.sum()*z.sz).std()*len(z)**.5/z.sz.sum()))));print('share of the Kalshi jump already in the Polymarket US price, by seconds after the jump');print(g.round(0).to_string())
# could you have bought the stale price?
X['px']=np.where(X.d>0,X.a,1-X.b);X['fair']=np.where(X.d>0,X.new,1-X.new);X['f10']=np.where(X.d>0,X.aft,1-X.aft);X['edge']=X.fair-X.px-fee(X.px)
W=P.drop_duplicates('ticker').set_index('ticker')
for lo,hi in((0,30),(30,60),(60,120),(120,300)):
  z=X[(X.o>lo)&(X.o<=hi)&X.px.between(.03,.97)].drop_duplicates(['k','T']);e=z[z.edge>=.02];print(f'{lo}-{hi}s: looks {len(z)}, still 2c+ cheap after fee {len(e)}, vs Kalshi 10 min later {100*(e.f10-e.px-fee(e.px)).mean() if len(e) else 0:+.1f}c per share')
J.to_pickle('J.pkl');X.to_pickle('X.pkl')
h=((J['T']%3600)//60);print('jumps by minute block',(h//5*5).value_counts().sort_index().to_dict())
