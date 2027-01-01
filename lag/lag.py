"""How fast does Polymarket US follow Kalshi? Record only: no orders, no keys.
Every 2 seconds, for the same bet on both sites (daily temperatures first, then live games and tennis): best buy and sell price.
When Polymarket US looks cheaper than Kalshi's fair price after fees, the size really on offer is saved too.
  data/lag/pairs/   what was matched    data/lag/quotes/  price changes    data/lag/offers/  cheap offers seen
"""
import csv, difflib, gzip, io, os, random, re, signal, subprocess, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests

U, K = "https://gateway.polymarket.us/v1/", "https://api.elections.kalshi.com/trade-api/v2/"
EVERY, REBUILD, SAVE, MAX, FEE = 2.0, 600, 1800, 100, .0695
LAST_DAY = "2027-01-04"  # a couple of days is the plan, so it stops by itself
SERIES = {"nba": ["KXNBAGAME"], "nhl": ["KXNHLGAME"], "nfl": ["KXNFLGAME"], "cfb": ["KXNCAAFGAME"], "cbb": ["KXNCAAMBGAME"],
          "wcbb": ["KXNCAAWBGAME"], "atp": ["KXATPMATCH", "KXATPCHALLENGERMATCH"], "wta": ["KXWTAMATCH", "KXWTACHALLENGERMATCH"],
          "itfme": ["KXITFMATCH"], "itfwo": ["KXITFWMATCH"]}
TENNIS = {"atp", "wta", "itfme", "itfwo"}
WX = {("KNYC", "high"): "KXHIGHNY", ("KMIA", "high"): "KXHIGHMIA", ("KMDW", "high"): "KXHIGHCHI", ("KLAX", "high"): "KXHIGHLAX",
      ("KSFO", "high"): "KXHIGHTSFO", ("KPHL", "high"): "KXHIGHPHIL", ("KAUS", "high"): "KXHIGHAUS", ("KSEA", "high"): "KXHIGHTSEA",
      ("KATL", "high"): "KXHIGHTATL", ("KNYC", "low"): "KXLOWTNYC", ("KMDW", "low"): "KXLOWTCHI", ("KAUS", "low"): "KXLOWTAUS"}
ALIAS = {"MON": "MTL", "WAS": "WSH", "GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "PHX": "PHO"}
ET = ZoneInfo("America/New_York")
COLS = {"pairs": ["ts", "market", "ticker", "group", "start", "us_side", "kalshi_side"],
        "quotes": ["ts", "site", "market", "bid", "ask", "bid_qty", "ask_qty"],
        "offers": ["ts", "market", "ticker", "side", "price", "qty", "fair", "k_bid", "k_ask", "edge"],
        "speed": ["id", "ts", "after", "market", "ticker", "side", "step", "seen", "fair", "edge", "best", "qty"]}
CHECKS, WATCH = (0, .5, 1, 1.5, 2.5), 3  # each cheap price is looked at again this many seconds later; at most 3 new ones a round
S, KS = requests.Session(), requests.Session()


def log(*a):
    print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)


def get(s, base, path, tries=4, **q):
    for i in range(tries):
        try:
            r = s.get(base + path, params=q, timeout=15)
            if r.status_code == 200:
                return r.json()
            if r.status_code != 429:
                return None
            time.sleep(min(10, float(r.headers.get("x-ratelimit-reset") or 1 + i)) + .2)
        except (requests.RequestException, ValueError):
            time.sleep(1 + i)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("(w)", " ")
    s = re.sub(r"\bstate\b", "st", re.sub(r"[^a-z ]", " ", s))
    return " ".join(s.split())


def same_team(us, k_name, k_code):
    code = (us["abbr"] or "").upper()
    if code and (code == k_code or ALIAS.get(code) == k_code or ALIAS.get(k_code) == code):
        return True
    a, b = norm(us["name"]), norm(k_name)
    return bool(a and b) and difflib.SequenceMatcher(None, a, b).ratio() >= .86


def same_player(us, k_name):
    a, b = us["name"], norm(k_name).split()
    last = norm(a.split(",")[0]).split() if "," in a else norm(a).split()[1:]
    return bool(last and b) and all(w in b for w in last)


def kalshi_games(leagues):
    out = {}
    for lg in leagues:
        for s in SERIES[lg]:
            d = get(KS, K, "markets", tries=12, series_ticker=s, status="open", limit=1000)
            for m in (d or {}).get("markets", []):
                x = re.match(r"[A-Z]+-(\d\d[A-Z]{3}\d\d)", m["event_ticker"])
                if x:
                    out.setdefault(lg, {}).setdefault(m["event_ticker"], dict(day=datetime.strptime(x[1], "%y%b%d").date(), m=[]))["m"].append(
                        (m["ticker"], m.get("yes_sub_title") or "", m["ticker"].rsplit("-", 1)[-1]))
            time.sleep(.6)
    return out


def games(now):
    """Games and matches going on now (or about to start) that are on both sites."""
    todo, pairs = [], []
    for e in us_events(now, startTimeMin=(now - timedelta(hours=6)).isoformat(), startTimeMax=(now + timedelta(minutes=15)).isoformat()):
        for m in e.get("markets") or []:
            p = (m.get("slug") or "").split("-")
            if p[0] != "aec" or len(p) < 3 or p[1] not in SERIES or m.get("closed"):
                continue
            side = {}
            for x in m.get("marketSides") or []:
                t = x.get("team") or {}
                side[bool(x.get("long"))] = dict(name=t.get("name") or x.get("description") or "", abbr=t.get("abbreviation"))
            try:
                t0 = datetime.fromisoformat(m["gameStartTime"].replace("Z", "+00:00"))
            except (KeyError, ValueError, AttributeError):
                continue
            if len(side) == 2 and now - timedelta(hours=6) < t0 < now + timedelta(minutes=15):
                todo.append((m["slug"], p[1], side, t0))
    KG = kalshi_games(sorted({x[1] for x in todo}))
    for slug, lg, side, t0 in todo:
        hits = []
        for g in KG.get(lg, {}).values():
            if len(g["m"]) != 2 or abs((g["day"] - t0.astimezone(ET).date()).days) > (1 if lg in TENNIS else 0):
                continue
            same = (lambda s, x: same_player(s, x[1])) if lg in TENNIS else (lambda s, x: same_team(s, x[1], x[2]))
            a, b = g["m"]
            if same(side[True], a) and same(side[False], b):
                hits.append(a)
            elif same(side[True], b) and same(side[False], a):
                hits.append(b)
        if len(hits) == 1:
            pairs.append((slug, hits[0][0], lg, t0.isoformat(), side[True]["name"], hits[0][1]))
    return pairs


def us_events(now, **q):
    out, off = [], 0
    while off < 1500:
        d = get(S, U, "events", limit=100, offset=off, closed="false", _=time.time_ns(), **q)
        e = (d or {}).get("events") or []
        out += e
        if len(e) < 100:
            return out
        off += 100
    return out


def weather(now):
    """Every temperature range that is on both sites and still in play."""
    wx = []
    for e in us_events(now, tagSlug="weather"):
        kind = "high" if e.get("title", "").startswith("Highest") else "low" if e.get("title", "").startswith("Lowest") else None
        for m in e.get("markets") or []:
            d = m.get("description") or ""
            st, day = re.search(r"\((K[A-Z0-9]{3})\)", d), re.search(r"(20\d\d-\d\d-\d\d)", d)
            if not kind or not st or not day or (st[1], kind) not in WX or m.get("closed"):
                continue
            c, a, b = re.search(r"between (-?\d+)\D+?(-?\d+)", d), re.search(r"less than or equal to (-?\d+)", d), re.search(r"greater than or equal to (-?\d+)", d)
            tail = f"B{(int(c[1]) + int(c[2])) / 2:.1f}" if c else f"T{int(a[1]) + 1}" if a else f"T{int(b[1]) - 1}" if b else None
            t = f"{WX[st[1], kind]}-{datetime.fromisoformat(day[1]).strftime('%y%b%d').upper()}-{tail}"
            if tail:
                wx.append((m["slug"], t, "weather", day[1], m.get("titleShort") or "", tail))
    good = {}
    for i in range(0, len(wx), 50):  # keep only ranges that exist on Kalshi and are still in play
        d = get(KS, K, "markets", tries=15, tickers=",".join(w[1] for w in wx[i:i + 50]), limit=100)
        if d is None:
            raise RuntimeError("Kalshi didn't answer for part of the weather list")
        for m in (d or {}).get("markets", []):
            if m.get("status") == "active" and float(m["yes_ask_dollars"] or 0) > .03 and float(m["yes_bid_dollars"] or 0) < .97:
                good[m["ticker"]] = 1
        time.sleep(.6)
    return [w for w in wx if w[1] in good]


def build(now):
    try:
        g = games(now)
    except Exception as e:  # weather matters most, so a games problem never stops it
        log("games skipped this time:", repr(e)[:150])
        g = []
    return (weather(now) + g)[:MAX]


class Lag:
    def __init__(self, folder="data/lag"):
        self.dir, self.buf, self.last, self.pairs, self.quit = folder, {k: [] for k in COLS}, {}, [], False
        self.known, self.offered, self.polls = set(), {}, [0, 0, 0]
        self.jobs, self.watchers = [], ThreadPoolExecutor(12)

    def rebuild(self, p):
        if p:
            self.pairs = p
        t = int(time.time())
        for x in p:
            if x[:2] not in self.known:
                self.known.add(x[:2])
                self.buf["pairs"].append([t, *x])
        n = {}
        for x in p:
            n[x[2]] = n.get(x[2], 0) + 1
        log("watching", len(p), n)

    def us(self):
        a = time.time()
        d = get(S, U, "markets", tries=1, slug=[p[0] for p in self.pairs], limit=100, _=time.time_ns())
        q = lambda x: float((x or {}).get("value") or "nan")
        return (a + time.time()) / 2, {m["slug"]: (q(m.get("bestBidQuote")), q(m.get("bestAskQuote")), "", "") for m in (d or {}).get("markets", [])}

    def kalshi(self):
        a = time.time()
        d = get(KS, K, "markets/orderbooks", tries=1, tickers=[p[1] for p in self.pairs])
        out = {}
        for b in (d or {}).get("orderbooks", []):
            o = b.get("orderbook_fp") or {}
            y, n = (max(o.get(k) or [["nan", "0"]], key=lambda x: float(x[0])) for k in ("yes_dollars", "no_dollars"))
            out[b["ticker"]] = (float(y[0]), round(1 - float(n[0]), 4), y[1], n[1])
        return (a + time.time()) / 2, out

    def note(self, t, site, slug, v):
        k = (site, slug)
        if str(self.last.get(k)) != str(v[:2]):
            self.last[k] = v[:2]
            self.buf["quotes"].append([round(t, 2), site, slug, *("" if x != x else f"{x:g}" for x in v[:2]), *v[2:]])

    def step(self, pool):
        f, g = pool.submit(self.us), pool.submit(self.kalshi)
        (tu, u), (tk, k) = f.result(), g.result()
        self.polls[0] += 1
        self.polls[1] += not u
        self.polls[2] += not k
        self.collect()
        cheap = []
        for slug, tick, *_ in self.pairs:
            if slug in u:
                self.note(tu, "U", slug, u[slug])
            if tick in k:
                self.note(tk, "K", slug, k[tick])
            if slug in u and tick in k:
                (b, a, *_), (kb, ka, *_) = u[slug], k[tick]
                if not ka - kb <= .06:  # also skips missing prices
                    continue
                fair = (ka + kb) / 2
                for side, px, fv in (("YES", a, fair), ("NO", 1 - b, 1 - fair)):
                    e = fv - px - FEE * px * (1 - px) if .02 < px < .98 else -1
                    if e >= .01 and time.time() - self.offered.get((slug, side), 0) > 5:
                        cheap.append((e, slug, tick, side, px, fv, kb, ka))
        for c in sorted(cheap, reverse=True)[:WATCH]:  # a few per round keeps us inside their limits
            self.offered[c[1], c[3]] = time.time()
            self.jobs.append(self.watchers.submit(self.watch, time.time(), *c))

    def watch(self, t0, e, slug, tick, side, px, fv, kb, ka):
        """Could an order still have bought it? Looks at the real order book now and a few more times."""
        rows, first = [], None
        for n, after in enumerate(CHECKS):
            if t0 + after < time.time() - .4:  # too late for this one
                continue
            time.sleep(max(0, t0 + after - time.time()))
            d = get(S, U, f"markets/{slug}/book", tries=1, _=time.time_ns())
            if not d:
                continue
            md = d.get("marketData") or {}
            lv = [(float(x["px"]["value"]), float(x["qty"])) for x in (md.get("offers" if side == "YES" else "bids") or [])]
            lv = [(p if side == "YES" else 1 - p, q) for p, q in lv]
            real = min((p for p, _ in lv), default=float("nan"))
            qty = round(sum(q for p, q in lv if p <= px + 1e-9), 2)
            now = time.time()
            rows.append([f"{t0:.2f}-{slug}-{side}", round(now, 2), round(now - t0, 2), slug, tick, side, n, f"{px:.4g}", f"{fv:.4g}", round(e, 4), f"{real:.4g}", qty])
            first = first or [round(now, 2), slug, tick, side, f"{real:.4g}", qty, f"{fv:.4g}", kb, ka, round(e, 4)]
            if qty < 1:  # gone (or only crumbs): no need to keep asking
                break
        return first, rows

    def collect(self, wait=False):
        """Finished checks go into the save buffers from the main loop only."""
        left = []
        for j in self.jobs:
            if not (j.done() or wait):
                left.append(j)
                continue
            try:
                first, rows = j.result(timeout=10)
            except Exception as x:
                log("check failed:", repr(x)[:120])
                continue
            if first:
                self.buf["offers"].append(first)
            self.buf["speed"] += rows
        self.jobs = left

    def save(self):
        stamp, n = f"{datetime.now(timezone.utc):%Y-%m-%d_%H%M%S}", {}
        for kind, rows in self.buf.items():
            if rows:
                os.makedirs(f"{self.dir}/{kind}", exist_ok=True)
                o = io.StringIO()
                csv.writer(o).writerows([COLS[kind], *rows])
                with open(f"{self.dir}/{kind}/{stamp}.csv.gz", "wb") as f:
                    f.write(gzip.compress(o.getvalue().encode(), 9))
                n[kind] = len(rows)
                self.buf[kind] = []
        log("saved", n, "| rounds, missed US, missed Kalshi:", self.polls)
        if os.environ.get("GIT_SYNC") != "1":
            return
        run = lambda *a: subprocess.run(["git", *a], capture_output=True, timeout=120).returncode
        try:
            subprocess.run([sys.executable, "lag/report.py"], timeout=300)
            run("add", self.dir, "lag/LAG.md")
            if run("diff", "--cached", "--quiet") != 0:
                run("commit", "-m", "lag: save")
            for _ in range(8):
                if run("push") == 0:
                    return
                time.sleep(random.uniform(1, 5))
                run("pull", "--rebase")
            log("WARNING: couldn't save to GitHub, will retry")
        except subprocess.TimeoutExpired:
            log("WARNING: saving timed out, will retry")

    def run(self, minutes):
        for s in (signal.SIGINT, signal.SIGTERM):
            signal.signal(s, lambda *_: setattr(self, "quit", True))
        end, nb, ns = time.time() + minutes * 60, 0, time.time() + SAVE
        with ThreadPoolExecutor(3) as pool:
            job = None
            while not self.quit and time.time() < end:
                t = time.time()
                if t >= nb and job is None:  # refresh the list in the background, recording goes on
                    job = pool.submit(build, datetime.now(timezone.utc))
                if job and job.done():
                    nb = t + (REBUILD if not job.exception() else 60)
                    if job.exception():
                        log("matching failed, keeping the old list:", repr(job.exception())[:200])
                    else:
                        self.rebuild(job.result())
                    job = None
                if self.pairs:
                    self.step(pool)
                if time.time() >= ns:
                    ns = time.time() + SAVE
                    self.save()
                time.sleep(max(.05, t + EVERY - time.time()))
        self.collect(wait=True)
        self.save()


if __name__ == "__main__":
    if f"{datetime.now(timezone.utc):%Y-%m-%d}" >= LAST_DAY:
        log("the test is over")
        sys.exit()
    Lag().run(float(sys.argv[1]) if len(sys.argv) > 1 else 335)
