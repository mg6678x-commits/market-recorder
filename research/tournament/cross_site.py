"""Same bet, two sites: buy YES on one and NO on the other. If both together cost under $1 after both fees, it pays no matter who wins."""
import glob,numpy as np,pandas as pd
R='/home/claude/market-recorder/data/lag/';rd=lambda k:pd.concat([pd.read_csv(f) for f in sorted(glob.glob(R+k+'/*'))],ignore_index=True)
Q,P=rd('quotes'),rd('pairs').drop_duplicates('market',keep='last');print(len(Q),'price changes',Q.site.value_counts().to_dict(),'markets',Q.market.nunique(),pd.to_datetime([Q.ts.min(),Q.ts.max()],unit='s'));print(P.group.value_counts().to_dict());print(Q.head(3).to_string())
fu=lambda p:.0695*p*(1-p);fk=lambda p:.07*p*(1-p);O=[];tt=0;us=[x for x in Q.site.unique() if x.lower()[0] in 'up'][0];grp=P.set_index('market').group;st=P.set_index('market').start
for m,g in Q.groupby('market'):
  g=g.sort_values('ts');a=g[g.site==us].drop_duplicates('ts',keep='last').set_index('ts');b=g[g.site!=us].drop_duplicates('ts',keep='last').set_index('ts')
  if a.empty or b.empty:continue
  T=np.union1d(a.index,b.index);a,b=a[['bid','ask','bid_qty','ask_qty']].reindex(T,method='ffill'),b[['bid','ask','bid_qty','ask_qty']].reindex(T,method='ffill');ok=a[['bid','ask']].notna().all(axis=1)&b[['bid','ask']].notna().all(axis=1)&(a.bid>0)&(b.bid>0)&(a.ask<1)&(b.ask<1);d=np.append(np.diff(T),0);d=np.minimum(d,1800);tt+=d[ok.values].sum()
  g1=1-(a.ask+1-b.bid)-fu(a.ask)-fk(1-b.bid);g2=1-(b.ask+1-a.bid)-fk(b.ask)-fu(1-a.bid)
  for n,x,qa,qb in(('buy YES on US, NO on Kalshi',g1,a.ask_qty,b.bid_qty),('buy YES on Kalshi, NO on US',g2,b.ask_qty,a.bid_qty)):
    v=(x>.003)&ok
    for run in np.split(np.where(v)[0],np.where(np.diff(np.where(v)[0])>1)[0]+1):
      if len(run):O.append((m,grp.get(m),n,T[run[0]],d[run].sum(),x.iloc[run].max(),x.iloc[run[0]],np.nanmin([qa.iloc[run[0]],qb.iloc[run[0]],1e9]),a.bid.iloc[run[0]],a.ask.iloc[run[0]],b.bid.iloc[run[0]],b.ask.iloc[run[0]],0))
O=pd.DataFrame(O,columns='market group way ts secs best first qty ub ua kb ka live'.split());print('market-hours watched',round(tt/3600),'| chances',len(O),'in',O.market.nunique(),'markets')
for lo in(0,2.5,5,10,60):z=O[O.secs>=lo];print('lasting %ss+: %d, avg gain %.1fc, middle size %.0f, money if all taken $%.2f'%(lo,len(z),100*z['first'].mean(),z.qty.median(),(z['first']*z.qty.clip(upper=200)).sum()))
z=O[O.secs>=5];print(z.groupby('group').agg(n=('first','size'),gain=('first','mean'),secs=('secs','median'),qty=('qty','median')).round(3).to_string());print(z.sort_values('secs',ascending=False).head(14)[['market','way','secs','first','qty','ub','ua','kb','ka']].to_string());O.to_pickle('/home/claude/cr/tour/cross_site.pkl')
