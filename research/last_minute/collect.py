"""Last minute of Kalshi's 15-minute coin markets: every trade (in half-second steps, both directions) next to the exchange price
second by second. Public data only, no orders, no keys.   python collect.py <coin> <minutes> <every nth market>"""
import csv, io, os, pickle, sys, time, zipfile
import numpy as np
import requests
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{HERE}/../kalshi_scan")
import scan
num, ep = scan.num, scan.ep
OUT = os.environ.get("DEEP_OUT", f"{HERE}/work")
clean = lambda x: num(str(x).replace(",", "").replace("$", "")) if x not in (None, "") else None
S, BACK, TAIL = requests.Session(), 1960, 65


def must(path, **q):
    for _ in range(6):
        d = scan.get(path, **q)
        if d is not None:
            return d
        time.sleep(15)
    raise SystemExit(f"Kalshi kept refusing {path}")            # a refusal must never look like "no more data"


def listing(series, pages=10 ** 9):
    rows = {}
    for path, extra in (("markets", {"status": "settled"}), ("historical/markets", {})):
        cur, n = None, 0
        while True:
            d = must(path, series_ticker=series, limit=1000, **extra, **({"cursor": cur} if cur else {}))
            for m in d.get("markets") or []:
                if m.get("result") in ("yes", "no") and m.get("floor_strike"):
                    rows[m["ticker"]] = (int(ep(m["close_time"])), m["ticker"], clean(m["floor_strike"]), int(m["result"] == "yes"), num(m.get("volume_fp")) or 0, clean(m.get("expiration_value")), path[0] == "h")
            cur, n = d.get("cursor"), n + 1
            if not cur or not d.get("markets") or n >= pages:
                break
    r = sorted(rows.values())
    print(series, len(r), time.strftime("%Y-%m-%d", time.gmtime(r[0][0])) if r else "", flush=True)
    return r


def day(coin, d):
    """One second closes of a UTC day from Binance's public archive (gaps keep the last price)."""
    p = np.full(86400, np.nan)
    for _ in range(4):
        try:
            r = S.get(f"https://data.binance.vision/data/spot/daily/klines/{coin}USDT/1s/{coin}USDT-1s-{d}.zip", timeout=90)
        except requests.RequestException:
            time.sleep(5)
            continue
        if r.status_code == 404:
            return None
        if r.status_code == 200:
            z = zipfile.ZipFile(io.BytesIO(r.content))
            for x in csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]))):
                if x[0].isdigit():
                    t = int(x[0])
                    t = t // 10 ** 6 if t > 10 ** 14 else t // 1000
                    p[t % 86400] = float(x[4])
            return p
        time.sleep(5)
    return None


def trades(t, end):
    """[step, side, lowest, highest, average price, shares]: side 1 = someone bought Yes, 0 = someone bought No, price of what they bought."""
    out, cur = {}, None
    for _ in range(12):
        d = scan.get("markets/trades", ticker=t, min_ts=end - TAIL, max_ts=end, limit=1000, **({"cursor": cur} if cur else {}))
        if d is None:
            return None
        for x in d.get("trades") or []:
            k = int((ep(x["created_time"]) - (end - TAIL)) * 2)
            y = x["taker_side"] == "yes"
            p, q = num(x["yes_price_dollars"] if y else x["no_price_dollars"]), num(x["count_fp"])
            if 0 <= k < 2 * TAIL and not x.get("is_block_trade"):
                a = out.setdefault((k, int(y)), [p, p, 0., 0.])
                a[0], a[1], a[2], a[3] = min(a[0], p), max(a[1], p), a[2] + p * q, a[3] + q
        cur = d.get("cursor")
        if not cur or not d.get("trades"):
            break
    return np.array([[k, y, a[0], a[1], a[2] / a[3], a[3]] for (k, y), a in sorted(out.items()) if a[3] > 0], dtype=np.float32).reshape(-1, 6)


def main(coin, minutes, nth, pages=10 ** 9):
    os.makedirs(OUT, exist_ok=True)
    stop, L = time.time() + minutes * 60, listing(f"KX{coin}15M", pages)
    strikes = {r[0]: r[2] for r in L}
    want = [r for r in L if (r[0] // 900) % nth == 0][::-1]            # newest first
    print(len(want), "markets to get", flush=True)
    days, got, t0, none = {}, [], time.time(), set()
    save = lambda: pickle.dump(dict(coin=coin, strikes=strikes, rows=got), open(f"{OUT}/lm_{coin}.pkl", "wb"))

    def px(a, b):
        o = []
        for d in range(a // 86400, (b - 1) // 86400 + 1):
            if d not in days and d not in none:
                v = day(coin, time.strftime("%Y-%m-%d", time.gmtime(d * 86400)))
                if v is None:
                    none.add(d)
                else:
                    days[d] = v
                    for k in [k for k in days if k > d + 2]:
                        del days[k]
            if d in none:
                return None
            o.append(days[d][max(0, a - d * 86400):b - d * 86400])
        return np.concatenate(o).astype(np.float32)
    for n, (end, t, strike, won, vol, val, old) in enumerate(want):
        if time.time() > stop:
            break
        p = px(end - BACK, end)
        if p is None or len(p) != BACK or np.isnan(p).mean() > .3:
            continue
        x = trades(t, end)
        if x is not None and len(x):
            got.append(dict(end=end, strike=strike, won=won, vol=vol, val=val, p=p, x=x))
        if n % 500 == 499:
            save()
            print(n + 1, len(got), time.strftime("%Y-%m-%d", time.gmtime(end)), f"{(n + 1) / (time.time() - t0):.2f}/s slowed {scan.slow[0]}", flush=True)
    save()
    print("finished", len(got), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), *[int(a) for a in sys.argv[4:]])
