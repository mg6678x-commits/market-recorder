import pandas as pd,numpy as np
R=pd.read_pickle('feat.pkl');out=[]
for s,G in R.groupby('st'):
  o=pd.read_csv(f'raw/obs_{s[1:]}.csv.gz',low_memory=False);o['t']=pd.to_datetime(o.valid);
  for c in('tmpf','dwpf','drct','sknt','alti'):o[c]=pd.to_numeric(o[c],errors='coerce')
  o=o.dropna(subset=['tmpf']).drop_duplicates('t').set_index('t').sort_index()
  N=pd.read_csv(f'raw/NBS_{s}.csv.gz',usecols=['runtime','ftime','tmp','dpt'],low_memory=False);N['runtime']=pd.to_datetime(N.runtime,format='ISO8601');N['ftime']=pd.to_datetime(N.ftime,format='ISO8601');N=N.drop_duplicates(['runtime','ftime'])
  # forecast for each valid time, from the run issued 6-12 h before it
  N['lead']=(N.ftime-N.runtime).dt.total_seconds()/3600;f=N[(N.lead>=6)&(N.lead<=12)].sort_values('lead').drop_duplicates('ftime').set_index('ftime').sort_index()
  ob=o.tmpf.reindex(f.index,method='nearest',tolerance=pd.Timedelta(minutes=40));od=o.dwpf.reindex(f.index,method='nearest',tolerance=pd.Timedelta(minutes=40))
  e=(ob-pd.to_numeric(f.tmp,errors='coerce'));ed=(od-pd.to_numeric(f.dpt,errors='coerce'));rows=[]
  for r in G.itertuples():
    dec=r.date-pd.Timedelta(hours=2) if r.when=='eve' else r.date+pd.Timedelta(hours=13)
    dec=dec-pd.Timedelta(minutes=10);z=o.loc[dec-pd.Timedelta(hours=26):dec];x={}
    if len(z)>5:
      l=z.iloc[-1];a=e.loc[dec-pd.Timedelta(hours=14):dec];b=ed.loc[dec-pd.Timedelta(hours=14):dec]
      p6=z.alti.loc[:dec-pd.Timedelta(hours=6)];d1=z.loc[:dec-pd.Timedelta(hours=23)]
      x=dict(e_last=a.iloc[-1] if len(a) else np.nan,e_mean=a.mean(),ed_last=b.iloc[-1] if len(b) else np.nan,ed_mean=b.mean(),o_t=l.tmpf,o_d=l.dwpf,o_w=l.sknt,o_dp=l.alti-(p6.iloc[-1] if len(p6) else np.nan),o_ch=l.tmpf-(d1.tmpf.iloc[-1] if len(d1) else np.nan),o_max=z.tmpf.loc[dec-pd.Timedelta(hours=12):].max(),o_min=z.tmpf.loc[dec-pd.Timedelta(hours=12):].min())
    rows.append(x)
  out.append(pd.concat([G.reset_index(drop=True),pd.DataFrame(rows)],axis=1))
pd.concat(out).to_pickle('feat2.pkl')
