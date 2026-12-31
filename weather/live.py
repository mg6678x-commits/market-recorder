"""Weather forecast vs market log. Record only: no orders, no keys.
Twice a day (5 PM ET for tomorrow, 8 AM ET for today): build the forecast from the same data the model was trained
on, read every Polymarket US high/low market, and save our chance next to the market's price.
  data/weather_log/  one row per market;  weather/history.csv  official forecasts and results for recent misses
"""
import io, json, math, os, random, subprocess, sys, tempfile, time
from datetime import datetime, timedelta, timezone
import lightgbm as lgb, numpy as np, pandas as pd, requests
import ecmwf, features as X, hrrr

HERE = os.path.dirname(os.path.abspath(__file__))
IEM = "https://mesonet.agron.iastate.edu"
RAOB = {"KNYC": "KOKX", "KMIA": "KMFL", "KMDW": "KDVN", "KLAX": "KNKX", "KSFO": "KOAK", "KPHL": "KIAD", "KAUS": "KFWD",
        "KSEA": "KUIL", "KATL": "KFFC", "KDSM": "KOAX"}
S = requests.Session()
S.headers["User-Agent"] = "weather-log (paper research)"


def get(url, **p):
    for i in range(6):
        try:
            r = S.get(url, params=p, timeout=120)
            if r.status_code == 200:
                return r
        except requests.RequestException:
            pass
        time.sleep(10 * (i + 1))
    raise SystemExit(f"could not reach {url}")


def pull(raw, D, dec):
    """The last few days of station data, in the same files the training used."""
    a, b = dec - timedelta(days=3), dec
    span = dict(sts=f"{a:%Y-%m-%dT00:00Z}", ets=f"{b:%Y-%m-%dT%H:%MZ}")
    for s in X.ST:
        pd.DataFrame([dict(station=s, date=str(D.date()), high=np.nan, low=np.nan)]).to_csv(f"{raw}/cli_{s}.csv", index=False)
        for model, keep in (("NBS", [0, 6, 7, 12, 13, 18, 19]), ("GFS", [6, 12, 18])):
            d = pd.read_csv(io.StringIO(get(IEM + "/cgi-bin/request/mos.py", station=s, model=model, format="csv", **span).text))
            h = pd.to_datetime(d.runtime, format="ISO8601").dt.hour
            d[h.isin(keep)].to_csv(f"{raw}/{model}_{s}.csv.gz", index=False)
            time.sleep(2)
        with open(f"{raw}/r.csv", "w") as f:
            f.write(get(IEM + "/cgi-bin/request/raob.py", station=RAOB[s], **span).text)
        pd.read_csv(f"{raw}/r.csv", na_values=["M"], low_memory=False).to_csv(f"{raw}/raob_{s}.csv.gz", index=False)
        time.sleep(2)
        t = get(IEM + "/cgi-bin/request/asos.py", station=s[1:], data=["tmpf", "dwpf", "drct", "sknt", "alti", "skyc1", "p01i"],
                tz="Etc/UTC", format="onlycomma", latlon="no", missing="empty", report_type=["3", "4"], **span).text
        pd.read_csv(io.StringIO(t), low_memory=False).to_csv(f"{raw}/obs_{s[1:]}.csv.gz", index=False)
        time.sleep(2)


def grids(D, when):
    H = [(D, when, h, s, *v) for j in [(D, when, h) for h in hrrr.H[when]] for _, _, h, s, *v in hrrr.job(j)]
    E = [r for (w, m), hs in ecmwf.H.items() if w == when for h in hs for r in ecmwf.job((D, w, m, h))]
    print(f"HRRR rows {len(H)}, European rows {len(E)}", flush=True)
    return (pd.DataFrame(H, columns=["date", "when", "h", "st", "t", "tm", "tx"]),
            pd.DataFrame(E) if E else pd.DataFrame(columns=["date", "when", "model", "h", "st", "2t", "2t_m"]))


def forecast(D, when, history):
    dec = X.decision(D, when)
    with tempfile.TemporaryDirectory() as raw:
        pull(raw, D, dec)
        R = X.base(raw)
        R = X.add_obs(R[R.when == when], raw)
    H, E = grids(D, when)
    if H.empty:
        raise SystemExit("no HRRR data yet")
    R = X.finish(X.add_ec(X.add_hrrr(R, H), E), history)
    R = R[(R.date == D) & (R.when == when)]
    out = []
    for kind, g in R.groupby("kind"):
        meta = f"{HERE}/models/{when}_{kind}.json"
        if not os.path.exists(meta):
            continue
        m = json.load(open(meta))
        load = lambda n: lgb.Booster(model_file=f"{HERE}/models/{when}_{kind}_{n}.txt")
        fs = m["features"]
        p = g.nbm + np.mean([load(i).predict(g[fs]) for i in range(3)], 0)
        sd = 1.25 * np.clip(load("sd").predict(g[fs]), .7, None) * m["scale"]
        out.append(g[["st", "date", "when", "kind", "nbm", "y"]].assign(ours=p, sd=sd))
    return pd.concat(out)


def chance(lo, hi, mu, sd):
    f = lambda x: .5 * (1 + math.erf((x - mu) / sd / 2 ** .5))
    return (1 if hi > 900 else f(hi + .5)) - (0 if lo < -900 else f(lo - .5))


def bucket(text):
    import re
    a = re.search(r"less than or equal to (-?\d+)", text)
    b = re.search(r"greater than or equal to (-?\d+)", text)
    c = re.search(r"between (-?\d+)\D+?(-?\d+)", text)
    return ((int(c[1]), int(c[2])) if c else (-999, int(a[1])) if a else (int(b[1]), 999) if b else None)


def markets(D):
    """Every open high/low market for this day: station, kind, range, prices."""
    import re
    rows, off = [], 0
    while True:
        E = get("https://gateway.polymarket.us/v1/events", tagSlug="weather", limit=100, offset=off, closed="false",
                _=time.time_ns()).json().get("events") or []
        for e in E:
            t = e.get("title") or ""
            kind = "high" if t.startswith("Highest") else "low" if t.startswith("Lowest") else None
            for m in e.get("markets") or []:
                d = m.get("description") or ""
                st, b = re.search(r"\((K[A-Z0-9]{3})\)", d), bucket(d)
                if not kind or not st or not b or str(D.date()) not in d or m.get("closed"):
                    continue
                q = lambda k: float((m.get(k) or {}).get("value") or "nan")
                rows.append(dict(market=m["slug"], event=e["slug"], st=st[1], kind=kind, lo=b[0], hi=b[1],
                                 bid=q("bestBidQuote"), ask=q("bestAskQuote"), fee=m.get("feeCoefficient")))
        if len(E) < 100:
            return pd.DataFrame(rows)
        off += 100


def update_history(new):
    """Add today's official forecasts and fill in final results (final about 36 hours after the day starts)."""
    path = f"{HERE}/history.csv"
    h = pd.read_csv(path, parse_dates=["date"])
    if new is not None:
        h = pd.concat([h, new[["st", "when", "kind", "date", "nbm"]]])
        h = h.sort_values("y", na_position="last").drop_duplicates(["st", "when", "kind", "date"])
    final = pd.Timestamp(datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=36)).normalize()
    todo = h[h.y.isna() & (h.date <= final)]
    for (s, y) in {(r.st, r.date.year) for r in todo.itertuples()}:
        c = {x["valid"]: x for x in get(IEM + "/json/cli.py", station=s, year=y).json().get("results", [])}
        for i, r in todo[(todo.st == s) & (todo.date.dt.year == y)].iterrows():
            v = pd.to_numeric((c.get(str(r.date.date())) or {}).get(r.kind), errors="coerce")
            if v == v:
                h.loc[i, ["y", "res"]] = v, v - r.nbm
        time.sleep(1)
    h = h[h.date >= h.date.max() - pd.Timedelta(days=100)].sort_values(["date", "st", "when", "kind"])
    h.to_csv(path, index=False)
    return h


def push():
    if os.environ.get("GIT_SYNC") != "1":
        return
    run = lambda *a: subprocess.run(["git", *a], capture_output=True, timeout=120).returncode
    run("add", "-A", "data", "weather/history.csv", "weather/SCOREBOARD.md")
    run("commit", "-m", "weather: log forecast")
    for _ in range(8):
        if run("push") == 0:
            return
        time.sleep(random.uniform(1, 6))
        run("pull", "--rebase")
    raise SystemExit("couldn't save to GitHub")


if __name__ == "__main__":
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    when = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("eve", "morn") else ("morn" if now.hour < 18 else "eve")
    D = pd.Timestamp(now.date()) + timedelta(days=1 if when == "eve" else 0)
    wait = (X.decision(D, when) - now).total_seconds()
    if wait >= 5400:
        raise SystemExit("too early: the forecasts this needs aren't out yet")
    if wait > 0:
        print(f"waiting {wait / 60:.0f} min for the {when} data", flush=True)
        time.sleep(wait)
    hist = update_history(None)
    hist["res"] = pd.to_numeric(hist.res, errors="coerce")
    F = forecast(D, when, hist)
    print(F.drop(columns=["y"]).round(1).to_string(index=False), flush=True)
    update_history(F)
    M = markets(D).merge(F[["st", "kind", "nbm", "ours", "sd"]], on=["st", "kind"])
    if M.empty:
        print("no matching markets open")
    else:
        M["our_chance"] = [round(chance(r.lo, r.hi, r.ours, r.sd), 4) for r in M.itertuples()]
        M.insert(0, "ts", int(time.time())), M.insert(1, "date", str(D.date())), M.insert(2, "when", when)
        os.makedirs("data/weather_log", exist_ok=True)
        M.round(3).to_csv(f"data/weather_log/{D.date()}_{when}.csv", index=False)
        print(f"logged {len(M)} markets in {M.event.nunique()} events")
    import grade
    with open(f"{HERE}/SCOREBOARD.md", "w") as f:
        f.write(grade.grade())
    push()
