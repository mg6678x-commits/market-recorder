import requests,time,json,datetime as dt,pandas as pd,sys
K='https://api.elections.kalshi.com/trade-api/v2/';SS=requests.Session()
def g(p,gap=.25,**q):
  for i in range(9):
    time.sleep(gap)
    try:r=SS.get(K+p,params=q,timeout=40)
    except requests.RequestException:time.sleep(3);continue
    if r.status_code==200:return r.json()
    if r.status_code!=429:print(p,r.status_code,r.text[:120]);return None
    time.sleep(1.5*(i+1))
  print('gave up',p)
SER={('KNYC','high'):'KXHIGHNY',('KMIA','high'):'KXHIGHMIA',('KMDW','high'):'KXHIGHCHI',('KLAX','high'):'KXHIGHLAX',('KSFO','high'):'KXHIGHTSFO',('KPHL','high'):'KXHIGHPHIL',('KAUS','high'):'KXHIGHAUS',('KSEA','high'):'KXHIGHTSEA',('KATL','high'):'KXHIGHTATL',
('KNYC','low'):'KXLOWTNYC',('KMIA','low'):'KXLOWTMIA',('KMDW','low'):'KXLOWTCHI',('KLAX','low'):'KXLOWTLAX',('KSFO','low'):'KXLOWTSFO',('KPHL','low'):'KXLOWTPHIL',('KAUS','low'):'KXLOWTAUS',('KSEA','low'):'KXLOWTSEA',('KATL','low'):'KXLOWTATL'}
def day(ev):return pd.Timestamp(dt.datetime.strptime(ev.split('-')[1],'%y%b%d'))
def rows(x,s,k):
  a,b,t=x.get('floor_strike'),x.get('cap_strike'),x.get('strike_type')
  lo,hi=(a,b) if t=='between' else (a+1,999) if t=='greater' else (a,999) if t=='greater_or_equal' else (-999,b-1) if t=='less' else (-999,b) if t=='less_or_equal' else (None,None)
  v=x.get('expiration_value')
  return dict(ticker=x['ticker'],ev=x['event_ticker'],st=s,kind=k,date=day(x['event_ticker']),lo=lo,hi=hi,won=int(x['result']=='yes') if x.get('result') in('yes','no') else None,val=v,vol=float(x.get('volume_fp') or 0),rule=(x.get('rules_primary') or '')[:200])
def quotes(cs):
  # last quote at or before the two decision times
  o={}
  return cs
if __name__=='__main__':
  M=[]
  for (s,k),ser in SER.items():
    cur=None;n=0
    while True:
      q=dict(series_ticker=ser,status='settled',limit=1000)
      if cur:q['cursor']=cur
      r=g('markets',**q)
      if not r:break
      for x in r['markets']:
        try:M.append(rows(x,s,k));n+=1
        except Exception as e:print('skip',x['ticker'],repr(e)[:60])
      cur=r.get('cursor')
      if not cur or not r['markets']:break
    print(s,k,ser,n,flush=True)
  M=pd.DataFrame(M).drop_duplicates('ticker');M=M[(M.date>='2026-11-01')&(M.date<='2026-12-30')];M.to_pickle('kal_mk.pkl');print(len(M),M.date.min(),M.date.max(),M.won.isna().sum())
  C=[]
  for D,G in M.groupby('date'):
    T=G.ticker.tolist();a=int((D-pd.Timedelta(hours=5)).timestamp());b=int((D+pd.Timedelta(hours=14)).timestamp())
    for i in range(0,len(T),60):
      r=g('markets/candlesticks',market_tickers=','.join(T[i:i+60]),start_ts=a,end_ts=b,period_interval=60)
      for m in (r or {}).get('markets',[]):
        for c in m['candlesticks']:C.append((m['market_ticker'],c['end_period_ts'],c['yes_bid'].get('close_dollars'),c['yes_ask'].get('close_dollars'),float(c.get('volume_fp') or 0)))
  C=pd.DataFrame(C,columns=['ticker','ts','bid','ask','v']);C.to_pickle('kal_px.pkl');print(len(C),C.ticker.nunique())
