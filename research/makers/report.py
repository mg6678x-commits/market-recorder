from makers import *
import json
import datetime as dt
A = json.load(open(f"{HERE}/../kalshi_scan/active.json"))
F = table()
F["cat"] = F.series.map(lambda s: A.get(s, [0, 0, "?"])[2])


def show(gs):
    print(pd.DataFrame([x for x in (line(k, g) for k, g in gs) if x]).to_string(index=False))


print(F.day.min(), F.day.max(), F.series.nunique(), "types")
show([("all", F)] + list(F.groupby("hours")) + list(F.groupby(["cat", "hours"])) + list(F.groupby(["side", "hours"])))
C=dt.date(2026,12,19)   # the pattern was seen on Dec 19-31; everything before is a fresh test
F['when']=np.where(F.day>=C,'Dec 19-31 (seen)','before Dec 19 (fresh)')
print('=====');show([('24h NO '+k,g) for k,g in F[(F.hours==24)&(F.side=='no')].groupby('when')]+[('24h all '+k,g) for k,g in F[F.hours==24].groupby('when')]+[('24h weather '+k,g) for k,g in F[(F.hours==24)&(F['cat']=='Climate and Weather')].groupby('when')]+[('24h NO sports '+k,g) for k,g in F[(F.hours==24)&(F.side=='no')&(F['cat']=='Sports')].groupby('when')]+[('4h '+k,g) for k,g in F[F.hours==4].groupby('when')])
