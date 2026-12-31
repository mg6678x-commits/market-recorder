"""Would waiting offers have worked? Uses the Kalshi scan's quotes (4 h and 24 h before the end). On the side priced
60-97c we offer 1c more than the best bid (so we are first in line) for up to 3 hours. It fills only if someone really
traded at our price or lower. Held to the end. Research only, no orders."""
import gzip, os, pickle, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
OUT, FEE = f"{HERE}/fills.pkl", lambda p: .0695 * p * (1 - p)


def offers():
    D = pd.read_csv(f"{HERE}/../kalshi_scan/quotes.csv.gz")
    D = D[~D.bid.isin(["early"])].assign(bid=lambda d: pd.to_numeric(d.bid, errors="coerce"), ask=lambda d: pd.to_numeric(d.ask, errors="coerce"))
    D = D.dropna(subset=["bid", "ask"]).drop_duplicates(["ticker", "hours"])
    y = D.assign(side="yes", b=D.bid, a=D.ask, w=D.won)
    n = D.assign(side="no", b=1 - D.ask, a=1 - D.bid, w=1 - D.won)
    F = pd.concat([y, n])
    gap = (F.a - F.b).round(4)
    return F[(F.b >= .59) & (F.b <= .96) & (gap >= .02) & (gap <= .12)]


def main(minutes):
    F, stop = offers(), time.time() + minutes * 60
    got = pickle.load(open(OUT, "rb")) if os.path.exists(OUT) else {}
    todo = [(s, g[i:i + 100]) for s, g in ((s, sorted(set(x.ticker))) for s, x in F.groupby("snap")) for i in range(0, len(g), 100)]
    todo = [(s, [t for t in g if (t, s) not in got]) for s, g in todo]
    todo = sorted((x for x in todo if x[1]), key=lambda x: -x[0])
    print(len(F), "offers,", len(todo), "requests", flush=True)
    for i, (snap, g) in enumerate(todo):
        if time.time() > stop:
            break
        d = scan.get("markets/candlesticks", market_tickers=",".join(g), start_ts=int(snap), end_ts=int(snap) + 3 * 3600, period_interval=60)
        if d is None:
            continue
        by = {m["market_ticker"]: m["candlesticks"] for m in d.get("markets", [])}
        for t in g:
            if t in by:
                p = [(x.get("price") or {}) for x in by[t] if x["end_period_ts"] > snap]
                lo, hi = [scan.num(x.get("low_dollars")) for x in p], [scan.num(x.get("high_dollars")) for x in p]
                got[(t, snap)] = (min((v for v in lo if v is not None), default=None), max((v for v in hi if v is not None), default=None))
        if i % 60 == 0:
            pickle.dump(got, open(OUT, "wb"))
            print(i, len(got), "slowed", scan.slow[0], flush=True)
    pickle.dump(got, open(OUT, "wb"))
    print("left", max(0, len(todo) - i - 1) if todo else 0)


def table():
    F, got = offers(), pickle.load(open(OUT, "rb"))
    k = [got.get(x) for x in zip(F.ticker, F.snap)]
    F = F.assign(ok=[x is not None for x in k], lo=[x[0] if x else None for x in k], hi=[x[1] if x else None for x in k])
    F = F[F.ok].copy()
    F["p"] = F.b + .01
    low = np.where(F.side == "yes", F.lo.astype(float), 1 - F.hi.astype(float))
    F["fill"] = low <= F.p + 1e-6
    F["roi"] = (F.w - F.p) / F.p
    F["take"] = (F.w - F.a - FEE(F.a)) / F.a
    F["day"] = pd.to_datetime(F.snap, unit="s").dt.date
    return F


def line(name, g):
    x = g[g.fill]
    if len(x) < 40 or x.event.nunique() < 20:
        return None
    a = x.groupby("event").roi.agg(["sum", "count"]).values
    i = np.random.default_rng(1).integers(0, len(a), (1000, len(a)))
    b = a[i, 0].sum(1) / a[i, 1].sum(1)
    d = sorted(g.day.unique())
    h = [x[x.day < d[len(d) // 2]].roi.mean(), x[x.day >= d[len(d) // 2]].roi.mean()]
    return {"": name, "offers": len(g), "filled": len(x), "events": len(a), "price": round(x.p.mean(), 2), "won": round(100 * x.w.mean(), 1),
            "roi": round(100 * x.roi.mean(), 1), "lo": round(100 * np.quantile(b, .05), 1), "hi": round(100 * np.quantile(b, .95), 1),
            "half1": round(100 * h[0], 1), "half2": round(100 * h[1], 1), "paying the ask": round(100 * g["take"].mean(), 1)}


if __name__ == "__main__":
    main(float(sys.argv[1]))
