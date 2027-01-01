"""Prices that contradict each other inside Kalshi: 'above K1' must cost at least as much as 'above K2' when K1 < K2."""
import pickle,re,numpy as np,pandas as pd
fee=lambda p:np.ceil(7*p*(1-p)*100)/10000      # 100 contracts, Kalshi 7% fee
M=pickle.load(open('/home/claude/cr/ghH/markets_H.pkl','rb'));RAW=pickle.load(open('/home/claude/cr/ghH/raw_H.pkl','rb'));tot=0;H=[]
for s,rows in M.items():
  if not re.search(r'(D|H|U)$',s) or 'MAXH' in s or 'MINH' in s:continue
  ev={}
  for tk,e,o,c,won,k,v in rows:
    if '-T' in tk and k is not None and tk in RAW:ev.setdefault(e,[]).append((float(k),tk,won,c))
  for e,L in ev.items():
    if len(L)<2:continue
    L.sort();T=sorted({t for _,tk,_,_ in L for t in RAW[tk][:,0]});T=np.array(T);c=max(x[3] for x in L);T=T[T<c-30];B=np.full((len(L),len(T)),np.nan);A=B.copy()
    for i,(k,tk,w,_) in enumerate(L):q=RAW[tk];j=np.searchsorted(T,q[:,0]);ok=(j<len(T));j2=np.clip(j,0,len(T)-1);ok&=T[j2]==q[:,0] if len(T) else False;B[i,j2[ok]],A[i,j2[ok]]=q[ok,1],q[ok,2]
    if not len(T):continue
    # buy YES on a lower strike, NO on any higher strike
    bb=np.where((B>0)&(A<1),B,np.nan);aa=np.where((A<1)&(A>0)&(B>0),A,np.nan);tot+=np.isfinite(aa).any(0).sum()
    for i in range(len(L)-1):
      hi=np.fmax.reduce(bb[i+1:],axis=0);cost=aa[i]+1-hi;f=fee(aa[i])+fee(1-hi);g=1-cost-f
      for j in np.where(g>.005)[0]:H.append((s,e,T[j],round((c-T[j])/60),g[j],aa[i][j],hi[j]))
H=pd.DataFrame(H,columns='type event t left gain buy sell'.split());print('event-minutes checked',tot,'| contradictions worth 0.5c+ after fees',len(H),'in',H.event.nunique(),'events')
if len(H):print(H.groupby('type').gain.agg(['size','mean','max']).round(3).sort_values('size',ascending=False).head(12).to_string());r=H.sort_values(['event','t']);r['next']=r.groupby(['event','buy']).t.diff()<=61;print('still there a minute later: %.0f%%'%(100*r.next.mean()))
