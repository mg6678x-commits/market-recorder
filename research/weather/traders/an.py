import pickle,json,pandas as pd,numpy as np
R=pickle.load(open('trades.pkl','rb'));T=pd.DataFrame([x for v in R.values() for x in v],columns=['ev','cid','w','side','oi','size','price','ts','pay','tx','slug'])
V={e['slug']:float(e.get('volume') or 0) for e in json.load(open('events.json'))};CT={}
print('dups',T.duplicated().sum());sg=np.where(T.side=='BUY',1,-1);T['pl']=sg*T['size']*(T.pay-T.price);T['usd']=T['size']*T.price
print('rows',len(T),'zero-sum check',round(T.pl.sum()),'usd',round(T.usd.sum()),'volume listed',round(sum(V[k] for k in R)))
T.to_pickle('T.pkl')
# events not ended cleanly
W=T.groupby('w').agg(pl=('pl','sum'),usd=('usd','sum'),n=('pl','size'),ev=('ev','nunique'))
print('wallets',len(W),'profitable %.0f%%'%(100*(W.pl>0).mean()),'made>$100:',(W.pl>100).sum(),'made>$1000:',(W.pl>1000).sum(),'lost>$100:',(W.pl<-100).sum(),'lost>$1000:',(W.pl<-1000).sum())
s=W.pl.sort_values(ascending=False);g=s[s>0];print('total won',round(g.sum()),'total lost',round(s[s<0].sum()),'top 20 share %.0f%%'%(100*g.head(20).sum()/g.sum()),'top 100 share %.0f%%'%(100*g.head(100).sum()/g.sum()))
b=W[W.n>=20];print('20+ trades: wallets',len(b),'profitable %.0f%%'%(100*(b.pl>0).mean()),'median',round(b.pl.median(),2))
W.to_pickle('W.pkl')
