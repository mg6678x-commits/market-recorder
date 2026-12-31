import requests,time,io,pandas as pd,os
for s in ['NYC','MIA','MDW','LAX','SFO','PHL','AUS','SEA','ATL','DSM']:
  f=f'raw/obs_{s}.csv.gz'
  if os.path.exists(f):continue
  P=[]
  for a,b in(('2025-01-01','2026-01-01'),('2026-01-01','2027-01-01')):
    for i in range(5):
      r=requests.get('https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py',params=dict(station=s,data=['tmpf','dwpf','drct','sknt','alti','skyc1','p01i'],sts=a+'T00:00Z',ets=b+'T00:00Z',tz='Etc/UTC',format='onlycomma',latlon='no',missing='empty',report_type=['3','4']),timeout=300)
      if r.status_code==200 and len(r.text)>500:P.append(pd.read_csv(io.StringIO(r.text),low_memory=False));break
      print(s,r.status_code,r.text[:60]);time.sleep(30)
    time.sleep(5)
  pd.concat(P).to_csv(f,index=False);print(s,sum(map(len,P)),flush=True)
