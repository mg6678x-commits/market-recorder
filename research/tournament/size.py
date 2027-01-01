import glob,numpy as np,pandas as pd
R='/home/claude/market-recorder/data/lag/';F=pd.concat([pd.read_csv(f) for f in sorted(glob.glob(R+'offers/*'))],ignore_index=True);O=pd.read_pickle('/home/claude/cr/tour/cross_site.pkl');print('US size checks',len(F),F.market.nunique(),'| size pct',F.qty.quantile([.1,.25,.5,.75,.9]).round(1).to_dict())
F['ts']=F.ts.astype(float);O=O.sort_values('ts');F=F.sort_values('ts');m=pd.merge_asof(O,F[['ts','market','qty','side','price']].rename(columns={'qty':'usq','ts':'t2'}).assign(ts=lambda d:d.t2),on='ts',by='market',direction='nearest',tolerance=3)
for lo in(0,2.5,5):
  z=m[m.secs>=lo];k=z[z.usq.notna()];q=np.minimum(k.usq,k.qty);print('lasting %ss+: %d chances, US size known for %d: middle %.1f shares, avg gain %.1fc, profit at real size $%.2f (scaled to all $%.2f)'%(lo,len(z),len(k),q.median(),100*k['first'].mean(),(q*k['first']).sum(),(q*k['first']).sum()/max(1,len(k))*len(z)))
k=m[m.usq.notna()&(m.secs>=2.5)];q=np.minimum(k.usq,k.qty);p=(q*k['first']).sort_values(ascending=False);print('share of profit from the 5 biggest: %.0f%%'%(100*p.head(5).sum()/p.sum()));print(k.groupby('group').size().to_dict())
