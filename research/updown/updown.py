"""Does the live BTC rule (buy the 85-95c side with 4 min left, sell if it drops to 30c, else hold) work on Kalshi's
15-minute and hourly markets? Public price history only, no orders, no keys.

python updown.py list 15M|H      settled markets of every 15-minute / hourly type -> work/markets_*.pkl
python updown.py quotes 15M|H    their 1-minute prices -> one row per market, minute and side at 60c+ -> work/rows_*.pkl
"""
import os, pickle, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
WORK = os.environ.get("UPDOWN_WORK", f"{HERE}/work")
os.makedirs(WORK, exist_ok=True)
MINS = {"15M": (1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 13, 14), "H": (1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40, 48, 55)}
STOP = .30
num, ep = scan.num, scan.ep
RAW = {}


def must(path, **q):
    """A refused request is an error, never 'no more data'."""
    for i in range(5):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(20)
    raise SystemExit(f"Kalshi kept refusing {path} {str(q)[:200]}")


def types(kind):
    S = must("series")["series"]
    f = {"15M": "fifteen_min", "H": "hourly"}[kind]
    skip = ("TPSMYANMAR", "KPOW", "TEMP", "HIGHNYD", "QUAKE")
    T = [s for s in S if (s.get("frequency") == f or (kind == "15M" and "15M" in s["ticker"])) and not any(k in s["ticker"] for k in skip)]
    T.sort(key=lambda s: ("BTC" not in s["ticker"], s["category"] != "Crypto", s["ticker"]))
    return [s["ticker"] for s in T if s["category"] == "Crypto" or not os.environ.get("CRYPTO_ONLY")]


def listing(kind):
    out = f"{WORK}/markets_{kind}.pkl"
    have = pickle.load(open(out, "rb")) if os.path.exists(out) else {}
    for s in types(kind):
        if s in have:
            continue
        rows, cur, seen = [], None, 0
        while True:
            d = must("markets", series_ticker=s, status="settled", limit=1000, **({"cursor": cur} if cur else {}))
            M = d.get("markets") or []
            seen += len(M)
            rows += [(m["ticker"], m["event_ticker"], ep(m["open_time"]), ep(m["close_time"]), int(m["result"] == "yes"),
                      m.get("floor_strike"), num(m.get("volume_fp")) or 0) for m in M
                     if m.get("result") in ("yes", "no") and (num(m.get("volume_fp")) or 0) > 0]
            cur = d.get("cursor")
            if not cur or not M:
                break
        have[s] = rows
        pickle.dump(have, open(out, "wb"))
        if seen:
            print(s, seen, "settled,", len(rows), "traded, back to",
                  time.strftime("%m-%d", time.gmtime(min((r[3] for r in rows), default=0))), scan.slow, flush=True)
    return have


def side_rows(candles, end, close, won, mins):
    """candles: (end_ts, bid close, ask close, bid low, ask high, bid open, ask open, trade low, trade high, volume)."""
    out, c = [], sorted(candles)
    for left in mins:
        t = end - 60 * left
        if t >= close - 30:
            continue
        i = max((k for k, q in enumerate(c) if q[0] <= t + 1), default=None)
        if i is None or t - c[i][0] > 300:
            continue
        q = c[i]
        for yes in (1, 0):
            bid, ask = (q[1], q[2]) if yes else (1 - q[2], 1 - q[1])
            if not (.60 <= ask <= .985 and bid > 0):
                continue
            sell = low = None
            for z in c[i + 1:]:
                b_close, b_low, b_open = (z[1], z[3], z[5]) if yes else (1 - z[2], 1 - z[4], 1 - z[6])
                traded = (z[7] if yes else (None if z[8] is None else 1 - z[8]))
                empty = z[1] <= .011 and z[2] >= .989 or z[0] >= close - 1     # the book is wiped when a market closes
                if (b_close <= STOP and not empty) or (b_low <= STOP and traded is not None and traded <= STOP + .02):
                    sell, low = min(STOP, b_open), max(b_low, 0)
                    break
            out.append((left, yes, round(ask, 4), round(bid, 4), won if yes else 1 - won, sell, low, q[9]))
    return out


def save(out, done, R):
    pickle.dump((done, R), open(out, "wb"))
    pickle.dump(RAW, open(out.replace("rows_", "raw_"), "wb"))


def quotes(kind):
    M = pickle.load(open(f"{WORK}/markets_{kind}.pkl", "rb"))
    out = f"{WORK}/rows_{kind}.pkl"
    ends = {}
    for s, rows in M.items():
        for r in rows:
            ends[r[1]] = max(ends.get(r[1], 0), r[3])      # some hourly markets close early once decided
    done, R = set(), []
    every = sorted(((ends[r[1]], s, r) for s, rows in M.items() for r in rows if r[0] not in done), key=lambda x: x[0])
    first = [x for x in every if x[1] in ("KXBTC15M", "KXBTCD")]      # the bot's own coin first
    for todo in (first, [x for x in every if x[1] not in ("KXBTC15M", "KXBTCD")]):
        collect(kind, todo, done, R, out)


def collect(kind, todo, done, R, out):
    span = {"15M": 15, "H": 60}[kind]
    print(len(todo), "markets to do", flush=True)
    i, t0, last = 0, time.time(), time.time()
    while i < len(todo):
        j = i                                              # as many markets as fit in 10,000 candles
        while j < len(todo) and j - i < 100 and (j - i + 1) * ((todo[j][0] - todo[i][0]) / 60 + span + 1) < 9500:
            j += 1
        g = todo[i:j]
        d = must("markets/candlesticks", market_tickers=",".join(x[2][0] for x in g), period_interval=1,
                 start_ts=int(g[0][0] - span * 60), end_ts=int(g[-1][0]))
        by = {m["market_ticker"]: m["candlesticks"] for m in d.get("markets", [])}
        for end, s, r in g:
            c = []
            for z in by.get(r[0], []):
                yb, ya, p = z["yes_bid"], z["yes_ask"], z.get("price") or {}
                f = lambda o, k, d_: d_ if num(o.get(k)) is None else num(o.get(k))
                c.append((z["end_period_ts"], f(yb, "close_dollars", 0), f(ya, "close_dollars", 1), f(yb, "low_dollars", 0),
                          f(ya, "high_dollars", 1), f(yb, "open_dollars", 0), f(ya, "open_dollars", 1),
                          num(p.get("low_dollars")), num(p.get("high_dollars")), num(z.get("volume_fp")) or 0))
            Q = side_rows(c, end, r[3], r[4], MINS[kind])
            R += [(s, r[1], r[0], end, r[5]) + q for q in Q]
            if Q:
                RAW[r[0]] = np.array([[np.nan if v is None else v for v in z] for z in sorted(c)], dtype="float64")
            done.add(r[0])
        i = j
        if time.time() - last > 240:
            last = time.time()
            save(out, done, R)
            print(f"{i}/{len(todo)} markets, {len(R)} rows, {time.time() - t0:.0f}s, slowed {scan.slow[0]}", flush=True)
    save(out, done, R)
    print("finished", len(done), "markets,", len(R), "rows", flush=True)


if __name__ == "__main__":
    {"list": listing, "quotes": quotes}[sys.argv[1]](sys.argv[2])
