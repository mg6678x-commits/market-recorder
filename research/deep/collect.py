"""Every settled match-winner market Kalshi has for a group of sports, with hourly prices before the end.
Public data only, no orders, no keys.   python collect.py <group> <minutes>   -> $OUT/<group>_list.pkl, <group>_px.pkl"""
import os, pickle, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
OUT = os.environ.get("DEEP_OUT", f"{HERE}/work")
G = {"try": "KXWNBAGAME",
     "tour": "KXATPMATCH KXWTAMATCH KXATPCHALLENGERMATCH KXWTACHALLENGERMATCH",
     "totals": "KXATPGTOTAL KXWTAGTOTAL",
     "itfm": "KXITFMATCH", "itfw": "KXITFWMATCH",
     "pro": "KXNFLGAME KXNBAGAME KXNHLGAME KXWNBAGAME KXMLBGAME", "college": "KXNCAAFGAME KXNCAAMBGAME KXNCAAWBGAME KXNCAABGAME",
     "soccer": "KXEPLGAME KXMLSGAME KXLALIGAGAME KXSERIEAGAME KXBUNDESLIGAGAME KXLIGUE1GAME KXUCLGAME KXUELGAME KXUECLGAME KXEFLCHAMPIONSHIPGAME KXLIGAMXGAME KXBRASILEIROGAME KXEREDIVISIEGAME KXLIGAPORTUGALGAME",
     "other": "KXUFCFIGHT KXBOXING KXTABLETENNISMATCH KXWTABLETENNISMATCH KXCS2GAME KXLOLGAME KXVALORANTGAME KXDOTA2GAME KXEUROLEAGUEGAME KXNBLGAME KXKHLGAME KXAHLGAME KXCRICKETTESTMATCH KXT20MATCH KXTENNISEXHIBITION"}
num, ep = scan.num, scan.ep


def must(path, **q):
    for _ in range(6):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(20)
    raise SystemExit(f"Kalshi kept refusing {path} {q}")


def listing(group):
    f = f"{OUT}/{group}_list.pkl"
    have = pickle.load(open(f, "rb")) if os.path.exists(f) else {}
    for s in G[group].split():
        if s in have:
            continue
        rows = {}
        for path, extra in (("markets", {"status": "settled"}), ("historical/markets", {})):
            cur = None
            while True:
                d = must(path, series_ticker=s, limit=1000, **extra, **({"cursor": cur} if cur else {}))
                for m in d.get("markets") or []:
                    if m.get("result") in ("yes", "no"):
                        rows[m["ticker"]] = dict(t=m["ticker"], e=m["event_ticker"], s=s, name=m.get("yes_sub_title"), title=m.get("title"),
                                                 id=next(iter((m.get("custom_strike") or {}).values()), None), rule=((m.get("rules_primary") or "")[:400] + " || " + (m.get("rules_secondary") or "")[:300]),
                                                 won=int(m["result"] == "yes"), o=ep(m["open_time"]), c=ep(m["close_time"]), x=ep(m.get("expected_expiration_time")),
                                                 occ=ep(m.get("occurrence_datetime")), vol=num(m.get("volume_fp")) or 0, old=path[0] == "h")
                cur = d.get("cursor")
                if not cur or not d.get("markets"):
                    break
        have[s] = list(rows.values())
        pickle.dump(have, open(f, "wb"))
        c = [r["c"] for r in have[s]]
        print(s, len(c), "markets", time.strftime("%Y-%m-%d", time.gmtime(min(c))) if c else "", flush=True)
    return have


def prices(group, minutes):
    L, f, stop = listing(group), f"{OUT}/{group}_px.pkl", time.time() + minutes * 60
    got, ev = pickle.load(open(f, "rb")) if os.path.exists(f) else {}, {}
    for s, rows in L.items():
        for r in rows:
            ev.setdefault((s, r["e"]), []).append(r)
    todo = []
    for (s, e), v in ev.items():
        v.sort(key=lambda r: r["t"])
        if group == "totals":                          # total games: the three middle lines of each match
            v.sort(key=lambda r: int(r["t"].split("-")[-1]) if r["t"].split("-")[-1].isdigit() else 0)
            todo += v[max(0, len(v) // 2 - 1):len(v) // 2 + 2]
            continue
        todo += v if len(v) == 3 else v[:1]            # two sides mirror each other; soccer has three
    low = ("M15 ", "W15 ")                             # the smallest events last
    todo = sorted((r for r in todo if r["t"] not in got), key=lambda r: (any(k in (r["rule"] or "") for k in low), -r["c"]))
    print(len(ev), "events,", len(todo), "price histories to get", flush=True)
    new = [r for r in todo if not r["old"]]
    for i in range(0, len(new), 60):                   # recent ones come many at a time
        g = sorted(new[i:i + 60], key=lambda r: r["c"])
        a, b = int(min(r["c"] for r in g) - 30 * 3600), int(max(r["c"] for r in g))
        while len(g) * ((b - a) / 3600 + 1) > 9500:
            g = g[1:]
            a = int(min(r["c"] for r in g) - 30 * 3600)
        d = scan.get("markets/candlesticks", market_tickers=",".join(r["t"] for r in g), start_ts=a, end_ts=b, period_interval=60)
        by = {m["market_ticker"]: m["candlesticks"] for m in (d or {}).get("markets", [])}
        for r in g:
            if r["t"] in by:
                got[r["t"]] = pack(by[r["t"]], r["c"])
    print("recent done", len(got), flush=True)
    t0, n = time.time(), 0
    for r in todo:
        if time.time() > stop:
            break
        if r["t"] in got:
            continue
        kind = f"historical/markets/{r['t']}/candlesticks" if r["old"] else f"series/{r['s']}/markets/{r['t']}/candlesticks"
        d = scan.get(kind, start_ts=int(r["c"] - 30 * 3600), end_ts=int(r["c"]), period_interval=60)
        if d is not None:
            got[r["t"]] = pack(d.get("candlesticks") or [], r["c"])
        n += 1
        if n % 500 == 0:
            pickle.dump(got, open(f, "wb"))
            print(n, len(got), f"{n / (time.time() - t0):.2f}/s slowed {scan.slow[0]}", flush=True)
    pickle.dump(got, open(f, "wb"))
    print("finished", len(got), "left", sum(r["t"] not in got for r in todo), flush=True)


def pack(c, end):
    out = []
    for z in c:
        if z["end_period_ts"] > end or z["end_period_ts"] < end - 30 * 3600:
            continue
        b, a, p = z.get("yes_bid") or {}, z.get("yes_ask") or {}, z.get("price") or {}
        g = lambda o, k: num(o.get(k + "_dollars", o.get(k)))
        out.append((z["end_period_ts"], g(b, "close"), g(a, "close"), num(z.get("volume_fp", z.get("volume"))) or 0, g(p, "low"), g(p, "high")))
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    prices(sys.argv[1], float(sys.argv[2]))
