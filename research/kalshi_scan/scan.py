"""One-off research scan of Kalshi's public price history. No orders, no keys.
For every market type: a random sample of settled markets, the bid/ask 4 h and 24 h before the scheduled end, and the
result. Then: which types were priced wrong in the first half, and did it repeat in the second half?"""
import csv, gzip, json, os, random, sys, time
from datetime import datetime, timezone
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
K = "https://api.elections.kalshi.com/trade-api/v2/"
S, OUT, SAMPLE, PAGES = requests.Session(), f"{HERE}/quotes.csv.gz", 600, 4
slow = [0]
ep = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() if s else None
num = lambda x: float(x) if x not in (None, "") else None


def get(path, **q):
    for i in range(12):
        try:
            r = S.get(K + path, params=q, timeout=60)
            if r.status_code == 200:
                time.sleep(.12)
                return r.json()
            if r.status_code not in (429, 500, 502, 503, 504):
                return None
            slow[0] += 1
        except requests.RequestException:
            pass
        time.sleep(min(20, 1 + i * 1.5))


def listing(series):
    out, cur = [], None
    for _ in range(PAGES):
        q = dict(status="settled", limit=1000, series_ticker=series)
        if cur:
            q["cursor"] = cur
        d = get("markets", **q)
        if not d or not d.get("markets"):
            break
        for m in d["markets"]:
            at = ep(m.get("occurrence_datetime") or m.get("expected_expiration_time"))
            if m.get("result") in ("yes", "no") and at:
                out.append((m["ticker"], m["event_ticker"], int(m["result"] == "yes"), ep(m["open_time"]), ep(m["close_time"]), at))
        cur = d.get("cursor")
        if not cur:
            break
    return out


def quotes(ms, hours):
    """Last quote at or before the snapshot. Markets not open yet are left out; ones already closed are marked."""
    rows, todo = [], {}
    for t, e, won, o, c, at in ms:
        snap = int((at - hours * 3600) // 3600 * 3600)
        if o > snap - 3600:
            continue
        if c <= snap:
            rows.append((t, e, won, hours, snap, "early", ""))
        else:
            todo.setdefault(snap, []).append((t, e, won))
    batch = []
    for snap, g in todo.items():
        for i in range(0, len(g), 100):
            batch.append((snap, g[i:i + 100]))
    for snap, g in batch:
        d = get("markets/candlesticks", market_tickers=",".join(x[0] for x in g), start_ts=snap - 7200, end_ts=snap, period_interval=60)
        q = {}
        for m in (d or {}).get("markets", []):
            c = [x for x in m["candlesticks"] if x["end_period_ts"] <= snap]
            if c:
                q[m["market_ticker"]] = (num(c[-1]["yes_bid"].get("close_dollars")), num(c[-1]["yes_ask"].get("close_dollars")))
        rows += [(t, e, won, hours, snap, *q[t]) for t, e, won in g if t in q]
    return rows


def main(minutes):
    stop = time.time() + minutes * 60
    A = json.load(open(f"{HERE}/active.json"))
    done = set(json.load(open(f"{HERE}/done.json"))) if os.path.exists(f"{HERE}/done.json") else set()
    todo = sorted((s for s in A if A[s][1] >= 2000 and s not in done), key=lambda s: -A[s][1])
    rnd = random.Random(5)
    for n, s in enumerate(todo):
        if time.time() > stop:
            break
        ms = listing(s)
        ev = {}
        for m in ms:
            ev.setdefault(m[1], []).append(m)
        pick, keys = [], list(ev)
        rnd.shuffle(keys)  # whole events at random, so a game's markets stay together
        for k in keys:
            pick += ev[k][:40] if len(ev[k]) <= 40 else rnd.sample(ev[k], 40)
            if len(pick) >= SAMPLE:
                break
        rows = [r for h in (4, 24) for r in quotes(pick, h)]
        new = not os.path.exists(OUT)
        with gzip.open(OUT, "at", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["series", "ticker", "event", "won", "hours", "snap", "bid", "ask"])
            w.writerows((s, *r) for r in rows)
        done.add(s)
        json.dump(sorted(done), open(f"{HERE}/done.json", "w"))
        if n % 20 == 0:
            print(f"{datetime.now(timezone.utc):%H:%M:%S} {n}/{len(todo)} {s}: {len(ms)} settled, {len(rows)} quotes, slowed {slow[0]}", flush=True)
    print("types finished", len(done), "of", len(done) + len([s for s in todo if s not in done]))


if __name__ == "__main__":
    main(float(sys.argv[1]))
