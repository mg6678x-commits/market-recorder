import pandas as pd,numpy as np,warnings,math;warnings.filterwarnings('ignore')
import lightgbm as lgb
R=pd.read_pickle('feat2.pkl');R['y']=pd.to_numeric(R.y,errors='coerce')
num=[c for c in R if c not in('st','date','when','kind')]
for c in num:R[c]=pd.to_numeric(R[c],errors='coerce')
R=R.dropna(subset=['y','nbm']).sort_values('date').reset_index(drop=True)
R=R[(R.y-R.nbm).abs()<30]
R['res']=R.y-R.nbm
# recent misses at this airport, only days whose result was already final (2+ days old)
out=[]
for k,g in R.groupby(['st','when','kind']):
  s=g.set_index('date').res.asfreq('D');g=g.set_index('date')
  g['b5']=s.shift(2).rolling(5,min_periods=2).mean();g['b20']=s.shift(2).rolling(20,min_periods=8).mean();g['b60']=s.shift(2).rolling(60,min_periods=20).mean();out.append(g.reset_index())
R=pd.concat(out).sort_values('date').reset_index(drop=True)
R['gd']=R.gfs-R.nbm;R['pd_']=R.nbm-R.prev;R['ld']=R.late-R.nbm;R['ed']=R.early-R.nbm;R['tm']=R.tmx-R.nbm;R['tn']=R.tmn-R.nbm;R['dd']=R.dpt-R.nbm
R['t850a']=R.t850*1.8+32-R.nbm;R['t925a']=R.t925*1.8+32-R.nbm
R['sc']=R.st.astype('category').cat.codes;R['s1']=np.sin(R.doy/58.1);R['c1']=np.cos(R.doy/58.1)
F={'A official forecast alone':None,
 'B + fix each airport\'s recent misses':['sc','b5','b20','b60','s1','c1','xnd'],
 'C + second forecast (GFS) and changes':['sc','b5','b20','b60','s1','c1','xnd','gd','pd_','ld','ed','tm','tn'],
 'D + sun, cloud, wind, humidity':['sc','b5','b20','b60','s1','c1','xnd','gd','pd_','ld','ed','tm','tn','dd','wsp','u','v','tu','tv','sky','mht','p12','gst','ssd','tsd','sol','snow'],
}
F['E + weather balloons']=F['D + sun, cloud, wind, humidity']+['t850a','t925a','t700','t500','d850','d700','d500','inv']
for c in('o_t','o_d','o_max','o_min'):R[c]=R[c]-R.nbm
F['F + live airport readings vs forecast']=F['E + weather balloons']+['e_last','e_mean','ed_last','ed_mean','o_t','o_d','o_w','o_dp','o_ch','o_max','o_min']
P=dict(objective='regression_l2',learning_rate=.03,num_leaves=12,min_data_in_leaf=60,feature_fraction=.6,bagging_fraction=.7,bagging_freq=1,lambda_l2=5,verbose=-1)
def fit(tr,fs,seeds=3):
  ms=[lgb.train({**P,'seed':s},lgb.Dataset(tr[fs],tr.res),300) for s in range(seeds)]
  return lambda x:np.mean([m.predict(x[fs]) for m in ms],0)
if __name__=='__main__':
  M=pd.date_range('2026-05-01','2026-12-01',freq='MS')
  for (w,k),G in R.groupby(['when','kind']):
    print('\n',w,k);base=None
    for n,fs in ((a,b) for a,b in F.items() if a[0] in 'AEF'):
      E=[]
      for m in M:
        tr=G[G.date<m-pd.Timedelta(days=2)];te=G[(G.date>=m)&(G.date<m+pd.offsets.MonthBegin(1))]
        E.append(te.assign(pred=te.nbm+(fit(tr,fs)(te) if fs else 0)))
      E=pd.concat(E);e=(E.y-E.pred);ab=e.abs();day=ab.groupby(E.date).mean()
      if base is None:base=day
      d=(base-day);print(f'  {n:42s} n {len(E)} avg miss {ab.mean():.3f}F  rmse {(e**2).mean()**.5:.3f}  rounded: exact or 1 off {100*((E.y-E.pred.round()).abs()<=1).mean():.1f}%  gain {d.mean():+.3f} (t {d.mean()/(d.std()/len(d)**.5) if d.std() else 0:.1f})')
