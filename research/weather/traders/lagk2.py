import pandas as pd,numpy as np
P,J,C=pd.read_pickle('pus.pkl'),pd.read_pickle('kj.pkl'),pd.read_pickle('k1m.pkl')
X=P[['t','market','date','kind','bid','ask','ask_qty','bid_qty']].merge(J[['market','ticker','won']],on='market').sort_values('t')
off={'same time':0,'30 min later':1800,'2 h later':7200}
X=pd.merge_asof(X,C,on='t',by='ticker',tolerance=900);X=X.dropna(subset=['kb','ka']);X['km']=(X.kb+X.ka)/2;X['pm']=(X.bid.fillna(0)+X.ask.fillna(1))/2
two=X.dropna(subset=['bid','ask']);print('rows',len(X),'markets',X.market.nunique());a=two[(two.km>.05)&(two.km<.95)]
print('typical gap between the two mid prices %.1fc, spread US %.1fc Kalshi %.1fc'%(100*(a.pm-a.km).abs().median(),100*(a.ask-a.bid).median(),100*(a.ka-a.kb).median()))
# who moves first: does the gap predict the later move of each side?
Y=a.sort_values('t');
for n,s in(('30 min',1800),('2 h',7200)):
  Z=pd.merge_asof(Y.assign(t2=Y.t+s).sort_values('t2'),Y[['t','market','pm','km']].rename(columns={'t':'t3','pm':'pm2','km':'km2'}),left_on='t2',right_on='t3',by='market',tolerance=900).dropna(subset=['pm2'])
  g=Z.km-Z.pm;print(f'{n}: Polymarket US closes {np.polyfit(g,Z.pm2-Z.pm,1)[0]*100:.0f}% of the gap, Kalshi closes {-np.polyfit(g,Z.km2-Z.km,1)[0]*100:.0f}%')
f=lambda p:.0695*p*(1-p)
print('buy on Polymarket US when it is cheaper than Kalshi (first time per market and side, hold to result)')
for th in(.02,.04,.06,.1):
  r=[]
  for (m),g in X.groupby('market'):
    for side in('Y','N'):
      px=g.ask if side=='Y' else 1-g.bid;fair=g.km if side=='Y' else 1-g.km;k=(px.between(.05,.95))&(fair-px-f(px)>=th)&((g.ka-g.kb)<=.06)
      if k.any():
        i=k.idxmax() if k.index.is_unique else k[k].index[0];p=px[i];w=g.won[i] if side=='Y' else 1-g.won[i];r.append((g.date[i],(w-p-f(p))/p,p,g.ask_qty[i] if side=='Y' else g.bid_qty[i],fair[i]-p-f(p)))
  r=pd.DataFrame(r,columns=['d','r','p','q','e'])
  if len(r):print(f'  edge {100*th:.0f}c+: {len(r)} bets, avg claimed edge {100*(r.e/r.p).mean():.0f}% of stake, ROI {100*r.r.mean():+.0f}% (se {100*r.r.std()/len(r)**.5:.0f}), avg price {r.p.mean():.2f}')
