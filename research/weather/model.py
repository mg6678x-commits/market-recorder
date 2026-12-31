import pandas as pd,numpy as np,glob,warnings,sys;warnings.filterwarnings('ignore')
from datetime import timedelta
ST=['KNYC','KMIA','KMDW','KLAX','KSFO','KPHL','KAUS','KSEA','KATL','KDSM']
def raob(s):
  try:d=pd.read_csv(f'raw/raob_{s}.csv.gz',low_memory=False,na_values=['M'])
  except FileNotFoundError:return None
  d.columns=[c.lower() for c in d.columns];tc=[c for c in d if 'valid' in c][0];d['t']=pd.to_datetime(d[tc],format='ISO8601')
  p=[c for c in d if c.startswith('pres')][0];T=[c for c in d if c.startswith('tmp')][0];W=[c for c in d if c.startswith('dwp')][0]
  o={}
  for t,g in d.groupby('t'):
    g=g.dropna(subset=[p,T]).sort_values(p)
    if len(g)<8:continue
    f=lambda c,x:np.interp(x,g[p].values.astype(float),g[c].astype(float).ffill().bfill().values)
    o[t]=dict(t925=f(T,925),t850=f(T,850),t700=f(T,700),t500=f(T,500),d850=f(T,850)-f(W,850),d700=f(T,700)-f(W,700),d500=f(T,500)-f(W,500),inv=f(T,925)-float(g[T].iloc[-1]))
  return pd.DataFrame(o).T.sort_index()
def load():
  R=[]
  for s in ST:
    c=pd.read_csv(f'raw/cli_{s}.csv',na_values=['M']);c['date']=pd.to_datetime(c.date);c=c.set_index('date')[['high','low']].apply(pd.to_numeric,errors='coerce')
    N=pd.read_csv(f'raw/NBS_{s}.csv.gz',low_memory=False);G=pd.read_csv(f'raw/GFS_{s}.csv.gz',low_memory=False)
    N=N.drop_duplicates(['runtime','ftime']);G=G.drop_duplicates(['runtime','ftime'])
    for d in(N,G):d['runtime']=pd.to_datetime(d.runtime,format='ISO8601');d['ftime']=pd.to_datetime(d.ftime,format='ISO8601')
    for k in('tmp','dpt','wsp','wdr','sky','gst','sol','mht','tws','twd','txn','xnd','p12','tsd','ssd','psn','pra'):N[k]=pd.to_numeric(N[k],errors='coerce')
    N['u']=N.wsp*np.sin(np.radians(N.wdr));N['v']=N.wsp*np.cos(np.radians(N.wdr));N['tu']=N.tws*np.sin(np.radians(N.twd));N['tv']=N.tws*np.cos(np.radians(N.twd))
    Ng=dict(list(N.groupby('runtime')));Gg=dict(list(G.groupby('runtime')));nr=np.array(sorted(Ng));gr=np.array(sorted(Gg));ra=raob(s)
    for D in c.index:
      for lab,dec in(('eve',D-timedelta(hours=2)),('morn',D+timedelta(hours=13))):
        i=np.searchsorted(nr,np.datetime64(dec-timedelta(minutes=80)),'right')-1;j=np.searchsorted(gr,np.datetime64(dec-timedelta(hours=4,minutes=30)),'right')-1
        if i<1 or j<0 or dec-pd.Timestamp(nr[i])>timedelta(hours=14):continue
        n=Ng[pd.Timestamp(nr[i])].set_index('ftime');g=Gg[pd.Timestamp(gr[j])].set_index('ftime');n0=Ng[pd.Timestamp(nr[i-1])].set_index('ftime')
        for kind,ft in(('high',D+timedelta(hours=24)),('low',D+timedelta(hours=12))):
          if ft not in n.index or n.txn.get(ft)!=n.txn.get(ft):continue
          w=n.loc[D+timedelta(hours=12):D+timedelta(hours=24)] if kind=='high' else n.loc[D:D+timedelta(hours=15)]
          late=n.loc[D+timedelta(hours=24):D+timedelta(hours=32)].tmp
          x=dict(st=s,date=D,when=lab,kind=kind,y=c[kind][D],nbm=n.txn[ft],xnd=n.xnd[ft],gfs=pd.to_numeric(g.n_x,errors='coerce').get(ft,np.nan),prev=n0.txn.get(ft,np.nan),
            late=late.min() if kind=='low' else late.max(),early=n.loc[D+timedelta(hours=5):D+timedelta(hours=9)].tmp.max())
          if len(w):x.update({k:w[k].mean() for k in('dpt','wsp','u','v','tu','tv','sky','mht','p12','gst','ssd','tsd')},sol=w.sol.max(),tmx=w.tmp.max(),tmn=w.tmp.min(),snow=w.psn.max())
          if ra is not None and len(ra):
            z=ra[ra.index<=(dec-timedelta(minutes=100)).to_datetime64()]
            if len(z) and dec-z.index[-1]<timedelta(hours=26):x.update(z.iloc[-1].to_dict())
          x['doy']=D.dayofyear;R.append(x)
  R=pd.DataFrame(R);return R
if __name__=='__main__':
  R=load();R.to_pickle('feat.pkl');print(R.groupby(['when','kind']).size());print(R.tail(3).T)
