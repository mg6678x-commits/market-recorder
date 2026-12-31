"""Does the live pre-match rule (ITF favourites at 75-90c, no M15/W15) hold on older matches? Kalshi's archive, read only."""
import csv, gzip, json, os, re, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
LIST, OUT = f"{HERE}/matches.json", f"{HERE}/old_prices.csv"
FEE = lambda p: .0695 * p * (1 - p)


def must(path, **q):
    """A refused request is an error here, never 'no more data'."""
    for _ in range(4):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(30)
    raise SystemExit(f"Kalshi kept refusing {path}")


def matches():
    if os.path.exists(LIST):
        return json.load(open(LIST))
    out = {}
    for s in ("KXITFMATCH", "KXITFWMATCH"):
        cur = None
        while True:
            q = dict(series_ticker=s, limit=1000, **({"cursor": cur} if cur else {}))
            d = must("historical/markets", **q)
            for m in d.get("markets", []):
                l = re.search(r"\b([MW])(15|25|35|40|50|60|75|80|100)\b", m.get("rules_primary") or "")
                if m.get("result") in ("yes", "no") and l and l[2] != "15" and m["event_ticker"] not in out:
                    out[m["event_ticker"]] = [m["ticker"], int(m["result"] == "yes"), scan.ep(m["close_time"]), l[1] + l[2]]
            cur = d.get("cursor")
            if not cur or not d.get("markets") or scan.ep(d["markets"][-1]["close_time"]) < 1777593600:  # back to May 1
                break
    L = sorted(out.values(), key=lambda x: -x[2])
    print(len(L), "matches listed", {g: sum(x[3][0] == g for x in L) for g in "MW"}, "back to", time.strftime("%Y-%m-%d", time.gmtime(L[-1][2])), flush=True)
    json.dump(L, open(LIST, "w"))
    return L


def report():
    D = pd.read_csv(OUT).dropna(subset=["bid", "ask"])
    D = D[D.ask - D.bid <= .06]
    a = D.assign(px=D.ask, w=D.won)
    b = D.assign(px=1 - D.bid, w=1 - D.won)
    F = pd.concat([a, b])
    F = F[F.px.between(.75, .90)]
    F["r"] = (F.w - F.px - FEE(F.px)) / F.px
    F["day"] = pd.to_datetime(F.close, unit="s").dt.normalize()

    def line(n, g):
        by = [x.values for _, x in g.r.groupby(g.day)]
        rng = np.random.default_rng(1)
        bs = [np.concatenate([by[i] for i in rng.integers(0, len(by), len(by))]).mean() for _ in range(2000)]
        return f"| {n} | {len(g)} | {g.px.mean():.3f} | {100 * g.w.mean():.1f}% | {100 * g.r.mean():+.1f}% | {100 * np.quantile(bs, .05):+.1f} to {100 * np.quantile(bs, .95):+.1f} |"
    out = [f"# Pre-match favourites, older matches\n\nITF singles, favourite 75-90c, no M15/W15, price 4 h before the match ended, after fees. {len(D):,} matches checked, {F.day.min().date()} to {F.day.max().date()}.\n",
           "| | Bets | Avg price | Won | ROI | 90% range |", "|---|---|---|---|---|---|", line("All", F)]
    out += [line(str(m), g) for m, g in F.groupby(F.day.dt.strftime("%Y-%m")) if len(g) > 9]
    out += [line(str(m), g) for m, g in F.groupby("level") if len(g) > 9]
    open(f"{HERE}/HISTORY.md", "w").write("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    stop, L = time.time() + float(sys.argv[1]) * 60, matches()
    done = set(pd.read_csv(OUT).ticker) if os.path.exists(OUT) else set()
    print(len(L), "matches,", len(done), "done", flush=True)
    new, bad = not os.path.exists(OUT), 0
    with open(OUT, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["ticker", "won", "close", "level", "bid", "ask"])
        for t, won, c, lv in L:
            if t in done:
                continue
            if time.time() > stop:
                break
            snap = int(c - 4 * 3600)
            d = scan.get(f"historical/markets/{t}/candlesticks", start_ts=snap - 7200, end_ts=snap, period_interval=60)
            if d is None:  # left for the next round, not written down as "no price"
                bad += 1
                if bad > 25:
                    break
                continue
            bad = 0
            q = [x for x in d.get("candlesticks", []) if x["end_period_ts"] <= snap]
            f_ = lambda x: x.get("close_dollars", x.get("close"))
            w.writerow([t, won, c, lv, *((f_(q[-1]["yes_bid"]), f_(q[-1]["yes_ask"])) if q else ("", ""))])
            f.flush()
    report()
    print("left", len(L) - len(pd.read_csv(OUT)))
