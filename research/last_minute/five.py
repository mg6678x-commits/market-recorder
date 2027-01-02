"""Last-minute trades of international Polymarket's 5-minute coin markets that settle on a 60-second average (since mid-August 2026).
Prices and sizes only: no wallet ids are kept. Public data, no orders, no keys.   python five.py <minutes> <coin> [<coin> ...]"""
import calendar, os, pickle, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
import requests
OUT, L = os.environ.get("DEEP_OUT", "work"), threading.local()
START, END = (calendar.timegm(time.strptime(d, "%Y-%m-%d")) for d in ("2026-08-14", "2027-01-01"))
stop = time.time() + 60 * float(sys.argv[1])


def get(u, **q):
    s = getattr(L, "s", None) or requests.Session()
    L.s = s
    for i in range(6):
        try:
            r = s.get(u, params=q, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1 + 1.5 * i)
    return None


def one(coin, ts):
    """None = couldn't read it, 0 = not a 60-second-average market, otherwise its result and last trades."""
    if time.time() > stop:
        return ts, None
    d = get("https://gamma-api.polymarket.com/events", slug=f"{coin}-updown-5m-{ts}")
    if not d:
        return ts, None
    e, T, cur = d[0], [], None
    m, k = e["markets"][0], e.get("eventMetadata") or {}
    px = m.get("outcomePrices")
    if "60s" not in e.get("description", "") or "priceToBeat" not in k or px not in ('["1", "0"]', '["0", "1"]'):
        return ts, 0
    for _ in range(12):
        j = get("https://data-api.polymarket.com/v2/trades", condition_id=m["conditionId"], limit=500, **({"cursor": cur} if cur else {}))
        if j is None:
            return ts, None
        x, g = j.get("data") or [], j.get("pagination") or {}
        T += [(t["timestamp"] - ts, t["outcome_index"], t["side"] == "BUY", t["price"], t["size"]) for t in x]
        cur = g.get("next_cursor")
        if not x or x[-1]["timestamp"] < ts + 215 or not g.get("has_more") or not cur:
            break
    return ts, dict(strike=k["priceToBeat"], final=k.get("finalPrice"), won=int(px == '["1", "0"]'), vol=m.get("volume"), t=[t for t in T if t[0] >= 215])


os.makedirs(OUT, exist_ok=True)
for coin in sys.argv[2:]:
    R, n, bad, t0 = {}, 0, 0, time.time()
    with ThreadPoolExecutor(12) as ex:
        for ts, r in ex.map(lambda t: one(coin, t), range(END - 300, START, -300)):
            n += 1
            bad += r is None
            if r is not None:
                R[ts] = r
            if n % 1000 == 0:
                print(coin, n, "failed", bad, f"{n / (time.time() - t0):.1f}/s", time.strftime("%m-%d", time.gmtime(ts)), flush=True)
            if time.time() > stop:
                break
    pickle.dump(R, open(f"{OUT}/five_{coin}.pkl", "wb"))
    print("finished", coin, len(R), flush=True)
