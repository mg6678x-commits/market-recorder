import json,sys,time,pandas as pd,numpy as np,eccodes as ec,requests,threading
from concurrent.futures import ThreadPoolExecutor
from hrrr import PT
B='https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com';loc=threading.local();IX={}
def S():
  if not hasattr(loc,'s'):loc.s=requests.Session()
  return loc.s
def dec(b):
  g=ec.codes_new_from_message(b)
  if not IX:
    la=ec.codes_get_array(g,'latitudes');lo=ec.codes_get_array(g,'longitudes');lo=np.where(lo>180,lo-360,lo)
    for s,(a,o) in PT.items():IX[s]=np.argsort((la-a)**2+((lo-o)*np.cos(np.radians(a)))**2)[:4]
  v=ec.codes_get_values(g);ec.codes_release(g);return {s:(v[i[0]],v[i].mean()) for s,i in IX.items()}
def job(a):
  D,w,m,h=a;run=D-pd.Timedelta(hours=12) if w=='eve' else D;f=int((D+pd.Timedelta(hours=h)-run)/pd.Timedelta(hours=1));p=f'{run:%Y%m%d}/{run:%H}z/'
  paths=[p+'ifs/0p25/oper/'] if m=='ifs' else [p+'aifs-single/0p25/oper/',p+'aifs/0p25/oper/']
  for q in paths:
    u=f'{B}/{q}{run:%Y%m%d%H}0000-{f}h-oper-fc'
    for i in range(7):
      try:
        r=S().get(u+'.index',timeout=30)
        if r.status_code in(403,404):break
        if r.status_code!=200:raise IOError(r.status_code)
        I={x['param']:x for x in map(json.loads,r.text.splitlines()) if x.get('levtype')=='sfc'};out={}
        for k in('2t','2d','mx2t3','mn2t3','tcc'):
          if k not in I or (k in('2d','tcc') and h!=18):continue
          o,l=I[k]['_offset'],I[k]['_length'];d=S().get(u+'.grib2',headers={'Range':f'bytes={o}-{o+l-1}'},timeout=60)
          if d.status_code!=206:raise IOError(d.status_code)
          for s,(x,y) in dec(d.content).items():out.setdefault(s,{})[k]=x;out[s][k+'_m']=y
        return [dict(date=D,when=w,model=m,h=h,st=s,**v) for s,v in out.items()]
      except Exception as e:err=e;time.sleep(1.5*2**i*np.random.uniform(.5,1))
    else:print('fail',u[-60:],err,flush=True)
  return []
H={('eve','ifs'):(9,12,15,18,21,24,30),('eve','aifs'):(12,18,24,30),('morn','ifs'):(18,21,24),('morn','aifs'):(18,24)}
if __name__=='__main__':
  a,b=sys.argv[1:3];J=[(D,w,m,h) for D in pd.date_range(a,b) for (w,m),hs in H.items() for h in hs];job(J[3]);t=time.time();out=[]
  with ThreadPoolExecutor(8) as ex:
    for i,r in enumerate(ex.map(job,J)):
      out+=r
      if i%1000==999:print(i+1,len(J),round(time.time()-t),flush=True)
  d=pd.DataFrame(out);d.to_pickle(f'raw/ec_{a}_{b}.pkl');print('done',a,b,len(d),round(time.time()-t),d.groupby(['when','model']).size().to_dict())
