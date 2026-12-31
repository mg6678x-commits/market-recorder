import requests,time,os,sys,io,json
import pandas as pd
S=requests.Session();S.headers['User-Agent']='wx research (paper)'
B='https://mesonet.agron.iastate.edu'
ST=['KNYC','KMIA','KMDW','KLAX','KSFO','KPHL','KAUS','KSEA','KATL','KDSM']
RA={'KNYC':'KOKX','KMIA':'KMFL','KMDW':'KDVN','KLAX':'KNKX','KSFO':'KOAK','KPHL':'KIAD','KAUS':'KFWD','KSEA':'KUIL','KATL':'KFFC','KDSM':'KOAX'}
def g(u,**p):
  for i in range(5):
    try:
      r=S.get(u,params=p,timeout=180)
      if r.status_code==200:return r
      print(u,r.status_code,r.text[:80],flush=True)
      if r.status_code in(404,422):return None
    except Exception as e:print('err',type(e).__name__,flush=True)
    time.sleep(20*(i+1))
os.makedirs('raw',exist_ok=True)
for s in ST:
  out=[]
  for y in(2025,2026):
    r=g(B+'/json/cli.py',station=s,year=y)
    out+=[dict(station=s,date=x['valid'],high=x['high'],low=x['low']) for x in r.json()['results']]
  pd.DataFrame(out).to_csv(f'raw/cli_{s}.csv',index=False)
Q=pd.date_range('2025-01-01','2027-01-01',freq='6MS')
for model in('GFS','NBS'):
  for s in ST:
    f=f'raw/{model}_{s}.csv.gz'
    if os.path.exists(f):continue
    P=[]
    for a,b in zip(Q[:-1],Q[1:]):
      r=g(B+'/cgi-bin/request/mos.py',station=s,model=model,sts=a.strftime('%Y-%m-%dT00:00Z'),ets=b.strftime('%Y-%m-%dT00:00Z'),format='csv')
      if r is None or len(r.text)<200:continue
      d=pd.read_csv(io.StringIO(r.text),low_memory=False);d['runtime']=pd.to_datetime(d.runtime,format='ISO8601');h=d.runtime.dt.hour
      keep={'GFS':[6,12,18],'NAM':[0,12],'LAV':[11,20],'NBS':[0,6,7,12,13,18,19]}[model];d=d[h.isin(keep)]
      P.append(d.dropna(axis=1,how='all'));time.sleep(4)
    if P:pd.concat(P).to_csv(f,index=False)
    print(model,s,sum(map(len,P)),time.strftime('%H:%M:%S'),flush=True)
for s,r0 in RA.items():
  f=f'raw/raob_{s}.csv.gz'
  if os.path.exists(f):continue
  P=[]
  for a,b in zip(Q[:-1],Q[1:]):
    r=g(B+'/cgi-bin/request/raob.py',station=r0,sts=a.strftime('%Y-%m-%dT00:00Z'),ets=b.strftime('%Y-%m-%dT00:00Z'))
    if r is None or len(r.text)<200:continue
    d=pd.read_csv(io.StringIO(r.text),na_values=['M'],low_memory=False);P.append(d[d.iloc[:,3:4].notna().any(axis=1)] if 0 else d);time.sleep(4)
  if P:pd.concat(P).to_csv(f,index=False)
  print('raob',s,sum(map(len,P)),flush=True)
print('DONE')
