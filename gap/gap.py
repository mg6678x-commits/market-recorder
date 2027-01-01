"""Gap bot, PAPER ONLY: it has no keys and no code that can place an order.

Idea: on Polymarket US 5-minute coin markets the gap between the buy and sell price is sometimes 10c or more (mostly DOGE
and ZEC), and posted offers pay no fee. We pretend to post 1c in front of the best bid, on both sides, and hold any fill
to the end. Two days of recorded prices said this might make about +2c a share, but could not show which offers would
really have filled. So a fill only counts here when the market shows it:
  traded   shares changed hands at our price or lower since the last look (we were first in line)
  crossed  the other side's best price came down to ours
Offers come down after 30 s, when someone outbids us, or when the coin moves against us. Taking one down needs one more
look (about 2 s), and fills in that time still count.
wide = gap 10c or more (the rule). narrow = 5-10c, kept only to compare.
"""
import csv, json, math, os, random, signal, statistics, subprocess, time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
G = "https://gateway.polymarket.us/v1"
COINS = "doge zec bnb hype eth sol xrp".split()
STEP, WINDOW, SAVE_EVERY = 2.0, 300, 1800
SHARES, WIDE, NARROW, MAX_FILLS = 5, .10, .05, 2          # 2 = most offers filled per side in one market
LIFE, FIRST, LAST, AGAINST = 30, 285, 20, .5             # seconds, seconds left, seconds left, normal moves
COLS = ["time_utc", "market", "coin", "band", "side", "price", "shares", "how", "gap", "seconds_left", "won", "profit"]
S = requests.Session()
S.headers["User-Agent"] = "gap paper bot (no orders)"
S.mount("https://", requests.adapters.HTTPAdapter(pool_maxsize=24))


def log(*a):
    print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)


def get(path, **p):
    p["_"] = time.time_ns()
    try:
        r = S.get(f"{G}/{path}", params=p, timeout=4)
        return r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None


def val(x):
    v = x.get("value") if isinstance(x, dict) else x
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


class Market:
    """The pretend offers in one 5-minute market."""

    def __init__(self, slug, coin, end):
        self.slug, self.coin, self.end = slug, coin, end
        self.offers, self.filled, self.traded = {}, {"Up": 0, "Down": 0}, None

    def look(self, now, bid, ask, last, traded, move):
        """One look at the market. move = the coin's last 4 seconds in normal-sized moves. Returns (fills, posted)."""
        fills, posted, left = [], [], self.end - now
        new = traded - self.traded if traded is not None and self.traded is not None else 0
        if traded is not None:
            self.traded = traded
        for side in ("Up", "Down"):
            up = side == "Up"
            b, a = (bid, ask) if up else (None if ask is None else 1 - ask, None if bid is None else 1 - bid)
            seen = None if last is None else last if up else 1 - last
            against = move is not None and (move if up else -move) < -AGAINST
            o = self.offers.get(side)
            if o and now - o["at"] >= 1.5:
                n, how = 0, ""
                if a is not None and a <= o["price"] + 1e-9:
                    n, how = o["shares"], "crossed"
                elif new > 1e-9 and seen is not None and seen <= o["price"] + 1e-9:
                    n, how = min(o["shares"], new), "traded"
                if n > 0:
                    fills.append(dict(market=self.slug, coin=self.coin, band=o["band"], side=side, price=o["price"],
                                      shares=round(n, 2), how=how, gap=o["gap"], seconds_left=round(left), end=self.end,
                                      time_utc=datetime.fromtimestamp(now, timezone.utc).isoformat(timespec="seconds")))
                    if not o.get("hit"):
                        self.filled[side] += 1
                    o["hit"] = True
                    o["shares"] = round(o["shares"] - n, 2)
                if o["shares"] <= 0.005 or o.get("stop"):
                    del self.offers[side]
                elif now - o["at"] >= LIFE or against or left <= LAST - 5 or (b is not None and b > o["price"] + 1e-9):
                    o["stop"] = True                       # comes down at the next look
            elif o and against:
                o["stop"] = True
            if side in self.offers or self.filled[side] >= MAX_FILLS or not LAST <= left <= FIRST:
                continue
            if a is None or b is None or against or move is None:
                continue
            gap, price = round(a - b, 4), round(b + .01, 4)
            if gap >= NARROW - 1e-9 and .05 < price < .95:
                band = "wide" if gap >= WIDE - 1e-9 else "narrow"
                self.offers[side] = dict(price=price, shares=SHARES, at=now, gap=gap, band=band)
                posted.append(band)
        return fills, posted


class Coin:
    """The coin's real price, and how big its last move was compared with normal."""

    def __init__(self, name):
        self.name, self.px, self.sigma, self.sized = name, deque(maxlen=1200), None, 0
        d = get("asset-prices/history", assets=f"crypto:{name}", **{"from": int(time.time()) - 1800}, bucket="ASSET_PRICE_BUCKET_1S")
        self.add(d)

    def add(self, d):
        try:
            for c in d["series"][0]["candles"]:
                t = int(c["timestamp"])
                if int(c.get("tickCount", 0)) > 0 and (not self.px or t > self.px[-1][0]):
                    self.px.append((t, float(c["close"])))
        except (TypeError, KeyError, IndexError, ValueError):
            pass

    def update(self, now):
        self.add(get("asset-prices/history", assets=f"crypto:{self.name}", **{"from": int(now) - 10}, bucket="ASSET_PRICE_BUCKET_1S"))
        if now - self.sized > 60 and len(self.px) > 60:
            out, t0 = [], None
            for t, p in self.px:
                if t0 is None or t - t0 >= 10:
                    if t0 is not None and t - t0 <= 20:
                        out.append(math.log(p / p0) / math.sqrt(t - t0))
                    t0, p0 = t, p
            if len(out) > 20:
                self.sigma, self.sized = statistics.pstdev(out) or None, now

    def move(self, now):
        if not self.px or not self.sigma or now - self.px[-1][0] > 8:
            return None
        t, p = self.px[-1]
        old = next((q for s, q in reversed(self.px) if s <= t - 4), None)
        return None if old is None else math.log(p / old) / (self.sigma * 2)


class Bot:
    def __init__(self):
        self.state = self.read("state.json") or {"offers": {}, "looks": 0, "missed": 0, "open": [],
                                                 "since": datetime.now(timezone.utc).isoformat(timespec="minutes")}
        self.markets, self.coins, self.quit = {}, {}, False
        self.pool = ThreadPoolExecutor(16)
        self.save_at, self.settle_at = time.time() + SAVE_EVERY, 0

    def read(self, name):
        try:
            with open(f"{HERE}/{name}") as f:
                return json.load(f)
        except (FileNotFoundError, ValueError):
            return None

    def tick(self):
        now = time.time()
        end = int(now) // WINDOW * WINDOW + WINDOW

        def one(c):
            slug = f"cpc{c}-{c}-updown-5m-{datetime.fromtimestamp(end - WINDOW, timezone.utc):%Y-%m-%d-%H%Mz}"
            self.coins[c].update(now)
            return c, slug, (get(f"markets/{slug}/bbo") or {}).get("marketData")
        for c, slug, d in self.pool.map(one, COINS):
            self.state["looks"] += 1
            if not d:
                self.state["missed"] += 1
                continue
            m = self.markets.get(c)
            if m is None or m.slug != slug:
                m = self.markets[c] = Market(slug, c, end)
            at = time.time()
            fills, posted = m.look(at, val(d.get("bestBid")), val(d.get("bestAsk")), val(d.get("lastTradePx")),
                                   val(d.get("sharesTraded")), self.coins[c].move(at))
            for band in posted:
                k = f"{c} {band}"
                self.state["offers"][k] = self.state["offers"].get(k, 0) + 1
            for f in fills:
                self.state["open"].append(f)
                log("paper fill", f["coin"], f["band"], f["side"], f["shares"], "@", f["price"], f["how"], f"gap {f['gap']:.2f}")

    def settle(self):
        now, keep = time.time(), []
        result = {}
        for f in self.state["open"]:
            if now < f["end"] + 15:
                keep.append(f)
                continue
            if f["market"] not in result:
                d = get(f"markets/{f['market']}/settlement")
                result[f["market"]] = val((d or {}).get("settlement"))
            v = result[f["market"]]
            if v is None:
                keep.append(f)
                continue
            won = v if f["side"] == "Up" else 1 - v
            row = {**f, "won": round(won, 2), "profit": round(f["shares"] * (won - f["price"]), 4)}
            path = f"{HERE}/fills.csv"
            new = not os.path.exists(path)
            with open(path, "a", newline="") as h:
                w = csv.DictWriter(h, COLS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)
        self.state["open"] = keep

    def report(self):
        rows = []
        if os.path.exists(f"{HERE}/fills.csv"):
            with open(f"{HERE}/fills.csv", newline="") as f:
                rows = list(csv.DictReader(f))
        self.for_app(rows)
        out = ["# Gap bot (paper, no orders)", "", f"Since {self.state['since']}. {SHARES} shares per offer, no fee, held to the end.", ""]
        for band, name in (("wide", "Gap 10c or more: the rule"), ("narrow", "Gap 5-10c: only for comparison")):
            out += [f"## {name}", "", "| Coin | Offers | Fills | Shares | Profit | Per share | Range by market |", "|---|---|---|---|---|---|---|"]
            for c in ["all"] + COINS:
                g = [r for r in rows if r["band"] == band and c in ("all", r["coin"])]
                offers = sum(n for k, n in self.state["offers"].items() if k.endswith(band) and c in ("all", k.split()[0]))
                if not offers:
                    continue
                sh, pl = sum(float(r["shares"]) for r in g), sum(float(r["profit"]) for r in g)
                out.append(f"| {c} | {offers} | {len(g)} | {sh:.0f} | {pl:+.2f} | {100 * pl / sh if sh else 0:+.1f}c | {spread(g)} |")
            out.append("")
        w = [r for r in rows if r["band"] == "wide"]
        out += ["Wide fills by how they happened: " + (", ".join(
            f"{h} {len(g)} ({100 * sum(float(r['profit']) for r in g) / max(.01, sum(float(r['shares']) for r in g)):+.1f}c a share)"
            for h in ("traded", "crossed") if (g := [r for r in w if r["how"] == h])) or "none yet") + ".",
            f"Looks that got no answer: {100 * self.state['missed'] / max(1, self.state['looks']):.1f}%."]
        with open(f"{HERE}/SCOREBOARD.md", "w") as f:
            f.write("\n".join(out) + "\n")

    def for_app(self, rows):
        """A small file for the phone app: totals, plus the rule's latest fills."""
        tot = {}
        for band in ("wide", "narrow"):
            for c in ["all"] + COINS:
                g = [r for r in rows if r["band"] == band and c in ("all", r["coin"])]
                n = sum(v for k, v in self.state["offers"].items() if k.endswith(band) and c in ("all", k.split()[0]))
                if n:
                    tot.setdefault(band, {})[c] = dict(offers=n, fills=len(g), shares=round(sum(float(r["shares"]) for r in g), 1),
                                                       profit=round(sum(float(r["profit"]) for r in g), 2), range=spread(g) if c == "all" else "")
        w = [r for r in rows if r["band"] == "wide"]
        keep = ("time_utc", "coin", "side", "price", "shares", "how", "won", "profit")
        with open(f"{HERE}/app.json", "w") as f:
            json.dump(dict(updated=int(time.time()), since=self.state["since"], shares=SHARES, totals=tot,
                           fills=[{k: r[k] for k in keep} for r in w[-1500:]], older=round(sum(float(r["profit"]) for r in w[:-1500]), 2),
                           open=[{k: f.get(k) for k in keep} for f in self.state["open"] if f["band"] == "wide"]), f)

    def save(self, sync=True):
        with open(f"{HERE}/state.json", "w") as f:
            json.dump({**self.state, "updated": int(time.time())}, f)
        self.report()
        self.save_at = time.time() + SAVE_EVERY
        if not sync or not os.environ.get("GIT_SYNC"):
            return
        git = lambda *a: subprocess.run(["git", *a], cwd=HERE, capture_output=True, text=True)
        git("add", ".")
        git("commit", "-qm", "gap paper bot: save")
        for i in range(8):
            if git("push", "-q").returncode == 0:
                return
            git("pull", "-q", "--rebase")
            time.sleep(random.uniform(1, 5))
        log("could not save to GitHub, will try again")

    def run(self, seconds):
        stop = time.time() + seconds
        self.coins = {c: Coin(c) for c in COINS}
        log("gap paper bot started, no orders possible")
        while time.time() < stop and not self.quit:
            t = time.time()
            try:
                self.tick()
                if t > self.settle_at:
                    self.settle()
                    self.settle_at = t + 20
                if t > self.save_at:
                    self.save()
            except Exception as e:  # one bad answer must not end the test
                log("problem:", repr(e)[:200])
            time.sleep(max(.05, STEP - (time.time() - t)))
        self.save()


def spread(rows):
    """90% range of cents per share, resampling whole markets."""
    g = {}
    for r in rows:
        x = g.setdefault(r["market"], [0, 0])
        x[0] += float(r["profit"])
        x[1] += float(r["shares"])
    if len(g) < 20:
        return "too few yet"
    g, rnd, z = list(g.values()), random.Random(1), []
    for _ in range(500):
        s = [rnd.choice(g) for _ in g]
        z.append(100 * sum(x[0] for x in s) / sum(x[1] for x in s))
    z.sort()
    return f"{z[25]:+.1f}c to {z[474]:+.1f}c"


if __name__ == "__main__":
    bot = Bot()
    signal.signal(signal.SIGTERM, lambda *a: setattr(bot, "quit", True))
    signal.signal(signal.SIGINT, lambda *a: setattr(bot, "quit", True))
    bot.run(float(os.environ.get("RUN_SECONDS", 330 * 60)))
