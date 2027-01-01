exec(open('cross.py').read().split("b=bets(D);print('hidden days")[0].split("for b in bl:")[0]);D=pd.read_pickle('hourly_cv.pkl')
exec("def bets"+open('cross.py').read().split("def bets")[1].split("b=bets(D);print('hidden days")[0])
b=bets(D);print('before the fix            ',s(b));print('  not traded yet when bet ',s(b[b.lv10==0]));print('  already traded          ',s(b[b.lv10>0]))
E=D[D.lv10>0].reset_index(drop=True);E['p']=np.nan                 # learn and bet only on markets that had traded in the last 10 minutes
for bb in bl:
  te=E.day.isin(bb).values;tr=np.where(~te)[0];ud=np.unique(E.day.values[tr]);v=np.random.default_rng(3).choice(ud,len(ud)//5,False);a,c=tr[~np.isin(E.day.values[tr],v)],tr[np.isin(E.day.values[tr],v)];f=lambda i,r=None:lgb.Dataset(E[X].iloc[i],E.y.iloc[i],init_score=E.L.values[i],reference=r);d=f(a);m=lgb.train(P,d,500,[f(c,d)],callbacks=[lgb.early_stopping(40,verbose=False)]);E.loc[te,'p']=sg(E.L.values[te]+m.predict(E.loc[te,X],raw_score=True))
for nm,k in(('underdogs <40c early',dict()),('underdogs <40c late',dict(early=False)),('favorites 60c+ early',dict(lo=.6,hi=.97)),('favorites 60c+ late',dict(lo=.6,hi=.97,early=False)),('middle early',dict(lo=.35,hi=.65)),('favorites early, 2c+ edge',dict(lo=.6,hi=.97,thr=.02)),('underdogs early, 2c+ edge',dict(thr=.02))):
  q=bets(E,**k);print('%-28s'%nm,s(q))
q=bets(E);print('by type');[print('%-16s'%t,s(q[q.type==t])) for t in q.groupby('type').size().sort_values(ascending=False).index[:12]]
m=(E.bid+E.ask)/2;print('no model, every underdog, traded already:',s(bets(E,rule=pd.Series(np.where(m<.5,1,-1),index=E.index))));print('no model, every favorite, traded already:',s(bets(E,lo=.6,hi=.97,rule=pd.Series(np.where(m>.5,1,-1),index=E.index))))
