import requests,json,time,collections
G='https://gamma-api.polymarket.com/'
E=[];off=0
while True:
  r=requests.get(G+'events',params=dict(tag_slug='daily-temperature',closed='true',end_date_min='2026-12-08T00:00:00Z',end_date_max='2026-12-30T23:59:00Z',limit=100,offset=off),timeout=60)
  if not r.ok:print(r.status_code,r.text[:200]);break
  d=r.json()
  if off==0:print(len(d),d[0]['slug'] if d else '')
  E+=d;off+=100
  if len(d)<100:break
print(len(E));json.dump(E,open('events.json','w'))
c=collections.Counter(e['slug'].split('-on-')[0] for e in E);print(len(c),c.most_common(70))
v=sum(float(e.get('volume') or 0) for e in E);print('volume',round(v));m=E[0]['markets'][0];print({k:m.get(k) for k in('question','conditionId','outcomePrices','volume','closedTime','endDate','feesEnabled')})
