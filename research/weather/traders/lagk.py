import sys;sys.path.insert(0,'/home/claude/wxlab')
import kal,pandas as pd,numpy as np,glob
D='/home/claude/mg6678x-commits/tennis-bot/data/weather/'
P=pd.concat([pd.read_csv(f,low_memory=False) for f in sorted(glob.glob(D+'prices_*.csv'))]);P=P[P.kind.isin(['high','low'])&P.date.isin(['2026-12-28','2026-12-29','2026-12-30'])]
P['t']=pd.to_datetime(P.ts,utc=True,format='ISO8601').astype('datetime64[s, UTC]').astype('int64');
for c in('lo','hi','bid','ask'):P[c]=pd.to_numeric(P[c],errors='coerce')
P['lo']=P.lo.replace(-999,-999);P['date']=pd.to_datetime(P.date)
M=pd.read_pickle('/home/claude/wxlab/kal_mk.pkl');M=M[M.date.isin(P.date.unique())]
J=P.drop_duplicates('market')[['market','station','kind','date','lo','hi']].merge(M,left_on=['station','kind','date','lo','hi'],right_on=['st','kind','date','lo','hi']);print('same-range markets on both',len(J),'of',P.market.nunique(),'| cities',J.st.nunique())
C=[]
for d,g in J.groupby('date'):
  a=int((d-pd.Timedelta(hours=12)).timestamp());b=int((d+pd.Timedelta(hours=30)).timestamp());T=g.ticker.tolist()
  for i in range(0,len(T),3):
    r=kal.g('markets/candlesticks',gap=.6,market_tickers=','.join(T[i:i+3]),start_ts=a,end_ts=b,period_interval=1)
    for m in (r or {}).get('markets',[]):
      for c in m['candlesticks']:C.append((m['market_ticker'],c['end_period_ts'],c['yes_bid'].get('close_dollars'),c['yes_ask'].get('close_dollars')))
C=pd.DataFrame(C,columns=['ticker','t','kb','ka']);C[['kb','ka']]=C[['kb','ka']].astype(float);C=C.sort_values('t');C.to_pickle('k1m.pkl');J.to_pickle('kj.pkl');P.to_pickle('pus.pkl');print(len(C),C.ticker.nunique())
