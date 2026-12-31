import pickle,numpy as np
RAW=pickle.load(open('/home/claude/cr/gh/raw_15M.pkl','rb'));M=pickle.load(open('/home/claude/cr/gh/markets_15M.pkl','rb'))
def grid(types):
  ends=sorted({r[3] for s in types for r in M[s]});ix={e:i for i,e in enumerate(ends)}
  # bid, ask, low trade, high trade, volume at the end of minute 1..14
  X=np.full((len(types),len(ends),15,5),np.nan);W=np.full((len(types),len(ends)),np.nan);K=W.copy()
  for a,s in enumerate(types):
    for tk,ev,o,c,won,k,v in M[s]:
      w=ix[c];W[a,w]=won;K[a,w]=float(k) if k is not None else np.nan
      r=RAW.get(tk)
      if r is None:continue
      last=[np.nan]*2
      m=np.round((r[:,0]-(c-900))/60).astype(int)
      for q,mm in zip(r,m):
        if 1<=mm<=14:X[a,w,mm]=[q[1],q[2],q[7],q[8],q[9]]
      for mm in range(2,15):
        if np.isnan(X[a,w,mm,0]):X[a,w,mm,:2]=X[a,w,mm-1,:2];X[a,w,mm,4]=0
  return np.array(ends),X,W,K
C=['KX%s15M'%c for c in 'BTC ETH SOL XRP DOGE BNB HYPE ZEC NEAR'.split()]
F=[s for s in M if M[s] and s not in C and 'LEAD' not in s]
pickle.dump((C,)+grid(C),open('coins.pkl','wb'));pickle.dump((F,)+grid(F),open('fin.pkl','wb'))
for n in('coins','fin'):
  T,e,X,W,K=pickle.load(open(n+'.pkl','rb'));print(n,len(T),len(e),np.isfinite(X[:,:,7,0]).mean().round(3),np.isfinite(W).sum())
