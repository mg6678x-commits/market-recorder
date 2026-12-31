import sys;sys.path.insert(0,'/home/claude/market-recorder/research/kalshi_scan')
import scan,pickle,time,json
from datetime import datetime,timezone
S=['KXITFMATCH','KXITFWMATCH','KXATPCHALLENGERMATCH','KXWTACHALLENGERMATCH','KXATPMATCH','KXWTAMATCH'];M=[];ep=scan.ep
for s in S:
  cur=None
  for p in range(8):
    q=dict(status='settled',limit=1000,series_ticker=s)
    if cur:q['cursor']=cur
    d=scan.get('markets',**q)
    if not d or not d.get('markets'):break
    if p==0:m=d['markets'][0];print(s,{k:m.get(k) for k in('ticker','title','yes_sub_title','open_time','close_time','occurrence_datetime','expected_expiration_time','early_close_condition')},'|',(m.get('rules_primary') or '')[:260],flush=True)
    M+=[dict(s=s,t=m['ticker'],e=m['event_ticker'],won=int(m['result']=='yes'),o=ep(m['open_time']),c=ep(m['close_time']),x=ep(m.get('occurrence_datetime') or m['expected_expiration_time']),name=m.get('yes_sub_title'),rule=m.get('rules_primary') or '',title=m.get('title') or '',vol=float(m.get('volume_fp') or 0)) for m in d['markets'] if m.get('result') in('yes','no')]
    cur=d.get('cursor')
    if not cur:break
  print(s,sum(1 for x in M if x['s']==s),min((x['c'] for x in M if x['s']==s),default=0),scan.slow,flush=True)
pickle.dump(M,open('m.pkl','wb'))
C={};T=sorted(M,key=lambda x:x['c'])
for i in range(0,len(T),60):
  b=T[i:i+60];lo=min(x['c'] for x in b)-20*3600;hi=max(x['c'] for x in b)
  if (hi-lo)/3600*len(b)>9500:
    parts=[b[j:j+15] for j in range(0,60,15)]
  else:parts=[b]
  for g in parts:
    if not g:continue
    d=scan.get('markets/candlesticks',market_tickers=','.join(x['t'] for x in g),start_ts=int(min(x['c'] for x in g)-20*3600),end_ts=int(max(x['c'] for x in g)),period_interval=60)
    for m in (d or {}).get('markets',[]):C[m['market_ticker']]=[(c['end_period_ts'],scan.num(c['yes_bid'].get('close_dollars')),scan.num(c['yes_ask'].get('close_dollars')),scan.num(c.get('volume_fp')) or 0,scan.num((c.get('price') or {}).get('high_dollars')),scan.num((c.get('price') or {}).get('low_dollars'))) for c in m['candlesticks']]
pickle.dump(C,open('c.pkl','wb'));print('candles for',len(C),'of',len(M),'slowed',scan.slow)
