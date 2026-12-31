import requests,eccodes as ec,numpy as np,pandas as pd,sys,os,time
from concurrent.futures import ThreadPoolExecutor
import threading
B='https://noaa-hrrr-bdp-pds.s3.amazonaws.com'
# airports first, then nearby stations used as neighbours
PT={'KNYC':(40.779,-73.969),'KMIA':(25.788,-80.317),'KMDW':(41.784,-87.755),'KLAX':(33.938,-118.387),'KSFO':(37.62,-122.365),'KPHL':(39.873,-75.227),'KAUS':(30.183,-97.68),'KSEA':(47.445,-122.314),'KATL':(33.63,-84.442),'KDSM':(41.534,-93.653)}
loc=threading.local();IX={}
def S():
  if not hasattr(loc,'s'):loc.s=requests.Session()
  return loc.s
def index(g):
  la=ec.codes_get_array(g,'latitudes');lo=ec.codes_get_array(g,'longitudes');lo=np.where(lo>180,lo-360,lo)
  for s,(a,o) in PT.items():
    d=(la-a)**2+((lo-o)*np.cos(np.radians(a)))**2;IX[s]=np.argsort(d)[:9]
def field(url,name):
  for i in range(3):
    try:
      r=S().get(url+'.idx',timeout=30)
      if r.status_code==404:return None
      L=r.text.splitlines();k=[j for j,l in enumerate(L) if name in l]
      if not k:return None
      a=int(L[k[0]].split(':')[1]);b=int(L[k[0]+1].split(':')[1])-1
      d=S().get(url,headers={'Range':f'bytes={a}-{b}'},timeout=60)
      if d.status_code!=206:raise IOError(d.status_code)
      g=ec.codes_new_from_message(d.content)
      if not IX:index(g)
      v=ec.codes_get_values(g);ec.codes_release(g)
      return {s:(v[IX[s][0]]*1.8-459.67,v[IX[s]].mean()*1.8-459.67,v[IX[s]].max()*1.8-459.67) for s in PT}
    except Exception as e:
      err=e;time.sleep(2*(i+1))
  print('fail',url[-45:],err,flush=True)
def job(a):
  D,w,h=a
  run=D-pd.Timedelta(hours=6) if w=='eve' else D+pd.Timedelta(hours=11);f=int((D+pd.Timedelta(hours=h)-run)/pd.Timedelta(hours=1))
  v=field(f'{B}/hrrr.{run:%Y%m%d}/conus/hrrr.t{run:%H}z.wrfsfcf{f:02d}.grib2',':TMP:2 m above ground:')
  return [] if v is None else [(D,w,h,s,*x) for s,x in v.items()]
H={'eve':(9,12,14,18,20,22,24,29),'morn':(18,20,22,24)}
if __name__=='__main__':
  a,b=sys.argv[1:3];n=int(sys.argv[3]) if len(sys.argv)>3 else 12
  J=[(D,w,h) for D in pd.date_range(a,b) for w in H for h in H[w]]
  job(J[0]);t=time.time();out=[]
  with ThreadPoolExecutor(n) as ex:
    for i,r in enumerate(ex.map(job,J)):
      out+=r
      if i%500==499:print(i+1,len(J),round(time.time()-t),flush=True)
  pd.DataFrame(out,columns=['date','when','h','st','t','tm','tx']).to_pickle(f'raw/hrrr_{a}_{b}.pkl');print('done',a,b,len(out),round(time.time()-t))
