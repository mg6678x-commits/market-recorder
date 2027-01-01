"""Live tennis, minute by minute: Kalshi's match-winner price through the match, plus the minute each set ended and who won it
(from the set-winner markets). Public data only, no orders, no keys.   python collect.py <group> <minutes> [max matches]"""
import os, pickle, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
num, ep = scan.num, scan.ep
OUT = os.environ.get("DEEP_OUT", f"{HERE}/work")
G = {"atp": "KXATP", "wta": "KXWTA", "chm": "KXATPCHALLENGER", "chw": "KXWTACHALLENGER", "itfm": "KXITF", "itfw": "KXITFW"}
SPAN = 330 * 60


def must(path, **q):
    for _ in range(6):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(20)
    raise SystemExit(f"Kalshi kept refusing {path} {q}")        # a refusal must never look like "no more data"


def listing(series, pages):
    rows = {}
    for path, extra in (("markets", {"status": "settled"}), ("historical/markets", {})):
        cur, n = None, 0
        while True:
            d = must(path, series_ticker=series, limit=1000, **extra, **({"cursor": cur} if cur else {}))
            for m in d.get("markets") or []:
                rows[m["ticker"]] = dict(t=m["ticker"], e=m["event_ticker"], s=series, name=m.get("yes_sub_title"), res=m.get("result"), o=ep(m["open_time"]), c=ep(m["close_time"]),
                                         occ=ep(m.get("occurrence_datetime")), vol=num(m.get("volume_fp")) or 0, rule=(m.get("rules_primary") or "")[:330], old=path[0] == "h")
            cur, n = d.get("cursor"), n + 1
            if not cur or not d.get("markets") or n >= pages:
                break
    c = [r["c"] for r in rows.values()]
    print(series, len(rows), time.strftime("%Y-%m-%d", time.gmtime(min(c))) if c else "", flush=True)
    return list(rows.values())


def pack(c):
    g = lambda o, k: num((o or {}).get(k + "_dollars", (o or {}).get(k)))
    out = [(z["end_period_ts"], g(z.get("yes_bid"), "close"), g(z.get("yes_ask"), "close"), num(z.get("volume_fp", z.get("volume"))) or 0) for z in c]
    return np.array([[t, -1 if b is None else b, -1 if a is None else a, v] for t, b, a, v in out], dtype=float).reshape(-1, 4)


def main(group, minutes, most=10 ** 9):
    os.makedirs(OUT, exist_ok=True)
    stop, pages = time.time() + minutes * 60, 2 if most < 10 ** 9 else 10 ** 9
    M, S = listing(G[group] + "MATCH", pages), listing(G[group] + "SETWINNER", pages)
    sets = {}
    for r in S:                                                # EVENT: KXATPSETWINNER-27JAN01HURKYM-2
        p = r["e"].split("-")
        if len(p) >= 3 and r["res"] in ("yes", "no"):
            sets.setdefault(p[1], {}).setdefault(p[2], []).append(r)
    by = {}
    for r in M:
        if r["res"] in ("yes", "no"):
            by.setdefault(r["e"].split("-")[1], []).append(r)
    todo = []
    for k, v in by.items():
        if k in sets and "1" in sets[k]:
            v.sort(key=lambda r: r["t"])
            todo.append(dict(k=k, m=v[0], sets=sets[k]))
    todo.sort(key=lambda x: -x["m"]["c"])
    todo = todo[:most]
    print(len(by), "matches,", len(todo), "with set times", flush=True)
    px, f = {}, f"{OUT}/live_{group}.pkl"
    save = lambda: pickle.dump(dict(list=todo, px=px), open(f, "wb"))
    jobs = []                                                  # the match, then the same player's set-2 and set-3 markets
    for x in todo:
        jobs.append((x["m"], x["m"]["c"] - SPAN, x["m"]["c"]))
    who = lambda r: r["t"].split("-")[-1]
    for x in todo:
        for n, before in (("2", "1"), ("3", "2")):
            y = [r for r in x["sets"].get(n, []) if who(r) == who(x["m"])]
            if y and x["sets"].get(before):
                jobs.append((y[0], x["sets"][before][0]["c"] - 900, y[0]["c"]))
    new, old = [j for j in jobs if not j[0]["old"]], [j for j in jobs if j[0]["old"]]
    for kind in (0, 1):
        g = []
        part = sorted((j for j in new if (j[0]["s"] == G[group] + "MATCH") == (kind == 0)), key=lambda j: j[2])
        for j in part + [None]:
            if j and (not g or (len(g) + 1) * ((max(j[2], g[-1][2]) - min(j[1], min(q[1] for q in g))) / 60 + 1) < 9500):
                g.append(j)
                continue
            if g:
                d = scan.get("markets/candlesticks", market_tickers=",".join(q[0]["t"] for q in g), start_ts=int(min(q[1] for q in g)), end_ts=int(max(q[2] for q in g)), period_interval=1)
                for m in (d or {}).get("markets", []):
                    px[m["market_ticker"]] = pack(m["candlesticks"])
            g = [j] if j else []
            if time.time() > stop:
                break
        save()
    print("recent done", len(px), "slowed", scan.slow[0], flush=True)
    t0 = time.time()
    for n, (r, a, b) in enumerate([j for j in new if j[0]["t"] not in px] + old):
        if time.time() > stop:
            break
        kind = f"historical/markets/{r['t']}/candlesticks" if r["old"] else f"series/{r['s']}/markets/{r['t']}/candlesticks"
        d = scan.get(kind, start_ts=int(a), end_ts=int(b), period_interval=1)
        if d is not None:
            px[r["t"]] = pack(d.get("candlesticks") or [])
        if n % 400 == 399:
            save()
            print(n + 1, len(px), f"{(n + 1) / (time.time() - t0):.2f}/s slowed {scan.slow[0]}", flush=True)
    save()
    print("finished", len(px), "of", len(jobs), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), *[int(x) for x in sys.argv[3:]])
