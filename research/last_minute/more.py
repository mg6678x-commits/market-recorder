"""The rest of Kalshi's 15-minute coin markets, newest first: the half collect.py skipped since Nov 19, then everything older (from
Kalshi's archive). Markets already decided a minute before the end are skipped, since nobody can bet them. Public data, no orders.
  python more.py <coin> <minutes> [only markets before this day, like 2026-08-19]"""
import calendar, math, os, pickle, sys, time
import numpy as np
import collect as c
CUT = 1795737600          # Nov 27 2026: older trades are in the archive
NEW = 1795046400          # Nov 19 2026: collect.py already has every second market since then


def close(p, strike):
    """False when the result was already settled for all practical purposes with a minute left (5+ times the usual swing away)."""
    p = p.astype(float)
    gap = strike - np.nanmean(p[-960:-900])
    r = np.diff(np.log(p[::10]))[-180:]
    sd = max(np.nanstd(r) / math.sqrt(10) * math.sqrt(20), 2e-5)
    return abs(math.log((p[-61] + gap) / strike)) / sd < 5


def main(coin, minutes, before=None):
    os.makedirs(c.OUT, exist_ok=True)
    stop, L, real = time.time() + minutes * 60, c.listing(f"KX{coin}15M"), c.scan.get
    want = [r for r in L if r[4] >= 300 and (r[0] < NEW or (r[0] // 900) % 2)][::-1]
    if before:
        end = calendar.timegm(time.strptime(before, "%Y-%m-%d"))
        want = [r for r in want if r[0] < end]
    print(len(want), "markets to look at", flush=True)
    strikes, days, got, asked, t0 = {r[0]: r[2] for r in L}, {}, [], 0, time.time()
    save = lambda: pickle.dump(dict(coin=coin, strikes=strikes, rows=got), open(f"{c.OUT}/more_{coin}.pkl", "wb"))

    def px(a, b):
        o = []
        for d in range(a // 86400, (b - 1) // 86400 + 1):
            if d not in days:
                days[d] = c.day(coin, time.strftime("%Y-%m-%d", time.gmtime(d * 86400)))
                for k in [k for k in days if k > d + 2]:
                    del days[k]
            if days[d] is None:
                return None
            o.append(days[d][max(0, a - d * 86400):b - d * 86400])
        return np.concatenate(o).astype(np.float32)
    for n, (end, t, strike, won, vol, val, old) in enumerate(want):
        if time.time() > stop:
            break
        p = px(end - c.BACK, end)
        if p is None or len(p) != c.BACK or np.isnan(p).mean() > .3 or not strike or not close(p, strike):
            continue
        c.scan.get = (lambda path, **q: real("historical/trades", **q)) if end < CUT else real
        x = c.trades(t, end)
        c.scan.get = real
        asked += 1
        if x is not None and len(x):
            got.append(dict(end=end, strike=strike, won=won, vol=vol, val=val, p=p, x=x))
        if asked % 400 == 0:
            save()
            print(n + 1, asked, len(got), time.strftime("%Y-%m-%d", time.gmtime(end)), f"{asked / (time.time() - t0):.2f}/s", flush=True)
    save()
    print("finished", len(got), "of", asked, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), *sys.argv[3:4])
