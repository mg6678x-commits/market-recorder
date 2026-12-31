"""Random 3-second slices of every trade on Kalshi, Nov 26 - Dec 30, then each market's result."""
import sys,time,random,pickle,os;sys.path.insert(0,'/home/claude/market-recorder/research/kalshi_scan');import scan
random.seed(7);A,B=1795669200,1798606800;N=int(sys.argv[1]);T={};M={}
if os.path.exists('t.pkl'):T,M=pickle.load(open('t.pkl','rb'))
ts=[random.randint(A,B) for _ in range(N)];t0=time.time()
for i,t in enumerate(ts):
  if t in T:continue
  R=[];cur=None
  for _ in range(2):
    d=scan.get('markets/trades',min_ts=t,max_ts=t+3,limit=1000,**({'cursor':cur} if cur else {}))
    if d is None:R=None;break
    R+=[(x['ticker'],float(x['yes_price_dollars']),x['taker_side'],float(x['count_fp']),scan.ep(x['created_time'])) for x in d['trades'] if not x.get('is_block_trade') and not x['ticker'].startswith('KXMVE')]
    cur=d.get('cursor')
    if not cur or not d['trades']:break
  if R is not None:T[t]=R
  need=[k for k in {x[0] for v in T.values() for x in v} if k not in M] if i%25==24 or i==N-1 else []
  for j in range(0,len(need),100):
    d=scan.get('markets',tickers=','.join(need[j:j+100]),limit=100)
    for m in (d or {}).get('markets',[]):M[m['ticker']]=(m['event_ticker'],m.get('result'),scan.ep(m['close_time']),scan.ep(m.get('open_time')),float(m.get('volume_fp') or 0))
  if i%25==24:
    pickle.dump((T,M),open('t.pkl','wb'));print(i+1,sum(map(len,T.values())),'trades',len(M),'markets',round(time.time()-t0),'s slow',scan.slow,flush=True)
pickle.dump((T,M),open('t.pkl','wb'));print('finished',flush=True)
