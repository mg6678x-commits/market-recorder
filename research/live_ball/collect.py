"""Basketball, minute by minute: Kalshi's game-winner price from just before the start to the end. Public data only, no orders, no keys.
python collect.py <series> <minutes> <shard> <shards>   -> $DEEP_OUT/min_<series>_<shard>.pkl"""
import os, pickle, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
num, ep = scan.num, scan.ep
OUT = os.environ.get("DEEP_OUT", f"{HERE}/work")
SPAN = 205 * 60


def must(path, **q):
    for _ in range(6):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(20)
    raise SystemExit(f"Kalshi kept refusing {path} {q}")        # a refusal must never look like "no more data"


def listing(series):
    ev = {}
    for path, extra in (("markets", {"status": "settled"}), ("historical/markets", {})):
        cur = None
        while True:
            d = must(path, series_ticker=series, limit=1000, **extra, **({"cursor": cur} if cur else {}))
            for m in d.get("markets") or []:
                if m.get("result") in ("yes", "no"):
                    ev.setdefault(m["event_ticker"], {})[m["ticker"]] = dict(t=m["ticker"], e=m["event_ticker"], s=series, name=m.get("yes_sub_title"), won=int(m["result"] == "yes"), c=ep(m["close_time"]), vol=num(m.get("volume_fp")) or 0, old=path[0] == "h")
            cur = d.get("cursor")
            if not cur or not d.get("markets"):
                break
    return [v[sorted(v)[0]] for _, v in sorted(ev.items())]


def pack(c):
    g = lambda o, k: num((o or {}).get(k + "_dollars", (o or {}).get(k)))
    out = [(z["end_period_ts"], g(z.get("yes_bid"), "close"), g(z.get("yes_ask"), "close"), num(z.get("volume_fp", z.get("volume"))) or 0) for z in c]
    return np.array([[t, -1 if b is None else b, -1 if a is None else a, v] for t, b, a, v in out], dtype=float).reshape(-1, 4)


def main(series, minutes, shard, shards):
    os.makedirs(OUT, exist_ok=True)
    stop, f, px = time.time() + minutes * 60, f"{OUT}/min_{series}_{shard}.pkl", {}
    L = listing(series)[shard::shards]
    print(series, shard, len(L), "games,", sum(r["old"] for r in L), "one by one", flush=True)
    save = lambda: pickle.dump(dict(list=L, px=px), open(f, "wb"))
    new, g = sorted((r for r in L if not r["old"]), key=lambda r: r["c"]), []
    for r in new + [None]:
        if r and (not g or (len(g) + 1) * ((r["c"] - g[0]["c"] + SPAN) / 60 + 1) < 9500):
            g.append(r)
            continue
        if g:
            d = scan.get("markets/candlesticks", market_tickers=",".join(q["t"] for q in g), start_ts=int(g[0]["c"] - SPAN), end_ts=int(g[-1]["c"]), period_interval=1)
            for m in (d or {}).get("markets", []):
                px[m["market_ticker"]] = pack(m["candlesticks"])
        g = [r] if r else []
    save()
    print("recent", len(px), flush=True)
    t0 = time.time()
    for n, r in enumerate(x for x in reversed(L) if x["t"] not in px):
        if time.time() > stop:
            break
        kind = f"historical/markets/{r['t']}/candlesticks" if r["old"] else f"series/{r['s']}/markets/{r['t']}/candlesticks"
        d = scan.get(kind, start_ts=int(r["c"] - SPAN), end_ts=int(r["c"]), period_interval=1)
        if d is not None:
            px[r["t"]] = pack(d.get("candlesticks") or [])
        if n % 300 == 299:
            save()
            print(n + 1, len(px), f"{(n + 1) / (time.time() - t0):.2f}/s slowed {scan.slow[0]}", flush=True)
    save()
    print("finished", len(px), "of", len(L), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]))
