"""Older Challenger matches (before Kalshi had set-winner markets): the match price minute by minute. When set 1 ended is worked out
later from the score and the match length. Public data only.   python older.py <minutes>"""
import os, pickle, sys, time
import collect as C
OUT = C.OUT


def main(minutes, most=10 ** 9):
    os.makedirs(OUT, exist_ok=True)
    stop, L = time.time() + minutes * 60, []
    for s in ("KXATPCHALLENGERMATCH", "KXWTACHALLENGERMATCH"):
        ev = {}
        for r in C.listing(s, 2 if most < 10 ** 9 else 10 ** 9):
            if r["res"] in ("yes", "no"):
                ev.setdefault(r["e"], []).append(r)
        for v in ev.values():
            v.sort(key=lambda r: r["t"])
            if len(v) == 2 and (v[0]["c"] < 1795478400 or s[2] == "W"):       # men before Nov 24 2026
                L.append(dict(v[0], other=v[1]["name"]))
    L = sorted(L, key=lambda r: -r["c"])[:most]
    print(len(L), "matches", flush=True)
    px, t0, save = {}, time.time(), lambda: pickle.dump(dict(list=L, px=px), open(f"{OUT}/older.pkl", "wb"))
    for n, r in enumerate(L):
        if time.time() > stop:
            break
        kind = f"historical/markets/{r['t']}/candlesticks" if r["old"] else f"series/{r['s']}/markets/{r['t']}/candlesticks"
        d = C.scan.get(kind, start_ts=int(r["c"] - 270 * 60), end_ts=int(r["c"]), period_interval=1)
        if d is not None:
            px[r["t"]] = C.pack(d.get("candlesticks") or [])
        if n % 500 == 499:
            save()
            print(n + 1, len(px), f"{(n + 1) / (time.time() - t0):.2f}/s slowed {C.scan.slow[0]}", flush=True)
    save()
    print("finished", len(px), flush=True)


if __name__ == "__main__":
    main(float(sys.argv[1]), *[int(a) for a in sys.argv[2:]])
