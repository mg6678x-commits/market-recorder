"""Outside data for the coins: 1-minute price, volume, number of trades and buyer-started volume (Binance public data),
options-implied volatility (Deribit DVOL), crowd mood (Fear & Greed), perpetual futures funding (OKX)."""
import requests,pickle,time
S=requests.Session();A=1794528000000;B=1798770000000;O={}
def get(u,**p):
  for i in range(6):
    try:
      r=S.get(u,params=p,timeout=20)
      if r.ok:return r.json()
      if r.status_code in(400,404):return None
    except Exception:pass
    time.sleep(3*(i+1))
for c in 'BTC ETH SOL XRP DOGE BNB HYPE ZEC NEAR PAXG EUR'.split():
  t=A;R=[]
  while t<B:
    d=get('https://data-api.binance.vision/api/v3/klines',symbol=c+'USDT',interval='1m',startTime=t,limit=1000)
    if not d:break
    R+=[(x[0]//1000,float(x[1]),float(x[2]),float(x[3]),float(x[4]),float(x[7]),int(x[8]),float(x[10])) for x in d];t=d[-1][0]+60000
  O[c]=R;print(c,len(R),flush=True);pickle.dump(O,open('spot.pkl','wb'))
if not O.get('HYPE'):
  t=A//1000;R=[]
  while t<B//1000:
    d=get('https://api.exchange.coinbase.com/products/HYPE-USD/candles',granularity=60,start=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(t)),end=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime(t+299*60)))
    R+=[(x[0],x[3],x[2],x[1],x[4],x[5]*x[4],0,0.) for x in sorted(d or [])];t+=300*60;time.sleep(.12)
  O['HYPE']=R;print('HYPE coinbase',len(R),flush=True)
V={}
for c in('BTC','ETH'):
  R=[];e=B
  while e>A:
    d=get('https://www.deribit.com/api/v2/public/get_volatility_index_data',currency=c,start_timestamp=A,end_timestamp=e,resolution=3600);x=d['result']['data'] if d else []
    if not x:break
    R=x+R;k=d['result'].get('continuation')
    if not k:break
    e=k
  V[c]=sorted({r[0]//1000:r[4] for r in R}.items());print('dvol',c,len(V[c]),flush=True)
f=get('https://api.alternative.me/fng/',limit=60);F=sorted((int(x['timestamp']),int(x['value'])) for x in f['data'])
U={}
for c in('BTC','ETH','SOL','XRP','DOGE'):
  R=[];a=''
  for _ in range(4):
    d=get('https://www.okx.com/api/v5/public/funding-rate-history',instId=c+'-USDT-SWAP',limit=100,**({'after':a} if a else {}))
    if not d or not d.get('data'):break
    R+=[(int(x['fundingTime'])//1000,float(x['realizedRate'])) for x in d['data']];a=d['data'][-1]['fundingTime']
  U[c]=sorted(R);print('funding',c,len(R),flush=True)
pickle.dump(dict(spot=O,dvol=V,fng=F,fund=U),open('spot.pkl','wb'));print('finished',flush=True)
