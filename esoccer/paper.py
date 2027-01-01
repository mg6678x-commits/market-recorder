"""eSoccer ratings against the real order book, paper only. No orders, no keys.
Every few minutes: learn from games that just ended, then for games starting in 2-8 minutes write down what each rule would buy.
Rules frozen Jan 1 2027, 6:20 PM ET, before the first bet (6:25 PM):
  ratings: our chance beats the real price by 4%+ after the fee
  blend:   halfway between our chance and the market's middle price, 2%+ after the fee
One bet a game per rule (the biggest edge), $5 filled through the offers that are really there, price 8-92c, held to the end.
  python esoccer/paper.py --minutes 330 --push      python esoccer/paper.py --once"""
import argparse, csv, gzip, json, os, subprocess, sys, time
from datetime import datetime, timedelta, timezone
import requests
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from model import Ratings, final, locked, parse
G, DATA = "https://gateway.polymarket.us/v1/", os.path.join(HERE, "data")
RULES, STAKE, LOW, HIGH, MIN_GAMES = {"ratings": .04, "blend": .02}, 5., .08, .92, 10
COLS = "time_utc start slug match rule pick side market seen price shares chance market_mid edge games status won profit size_conf profit_conf".split()
GAMES = ["start", "slug", "lg", "pa", "pb", "a", "b"]
S = requests.Session()
fee = lambda p: .0695 * p * (1 - p)
iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ")
now = lambda: datetime.now(timezone.utc)
when = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))


def get(path, **q):
    for i in range(6):
        try:
            r = S.get(G + path, params=q, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
        except (requests.RequestException, ValueError):
            pass
        time.sleep(1 + 2 * i)
    return None


def events(**q):
    """Every event asked for, or None if a page couldn't be read."""
    out, off = {}, 0
    while True:
        d = get("events", tagSlug="efootball", limit=100, offset=off, **q)
        if d is None:
            return None
        e = d.get("events") or []
        out.update({v["slug"]: v for v in e})
        if len(e) < 100:
            return list(out.values())
        off += 100


def levels(book):
    """(offers to buy yes, offers to buy no) as [price, shares], cheapest first."""
    d = (book or {}).get("marketData") or {}
    ask = [(float(x["px"]["value"]), float(x["qty"])) for x in d.get("offers") or d.get("asks") or []]
    bid = [(float(x["px"]["value"]), float(x["qty"])) for x in d.get("bids") or []]
    return sorted(ask), sorted((round(1 - p, 4), q) for p, q in bid)


def fill(offers, dollars):
    """Average price and shares for spending this much on the offers that are there, or None if there aren't enough."""
    left = dollars
    got = 0.
    for p, q in offers:
        take = min(q, left / p) if p > 0 else 0
        got += take
        left -= take * p
        if left < 1e-9:
            return dollars / got, got
    return None


def pick(rule, chances, books):
    """The best bet in a game for a rule: (edge, which result, yes/no, seen, price, shares, chance, middle), or None."""
    best = None
    for w, (c, (yes, no)) in enumerate(zip(chances, books)):
        if not yes or not no:
            continue
        mid = (yes[0][0] + 1 - no[0][0]) / 2
        mine = c if rule == "ratings" else (c + mid) / 2
        for side, offers, mc in (("yes", yes, mine), ("no", no, 1 - mine)):
            f = fill(offers, STAKE)
            if f and LOW <= f[0] <= HIGH:
                e = mc - f[0] - fee(f[0])
                if e >= RULES[rule] and (not best or e > best[0]):
                    best = e, w, side, offers[0][0], f[0], f[1], mc, mid
    return best


def grade(bet, goals):
    """$1 profit for a finished bet."""
    w = 0 if goals[0] > goals[1] else 1 if goals[0] == goals[1] else 2
    won = (w == int(bet["pick"])) == (bet["side"] == "yes")
    p = float(bet["price"])
    return won, ((1 - p if won else -p) - fee(p)) / p


def conf(chance, p):
    return max(.25, min(3, (chance - p - fee(p)) / (1 - p) / .25))


class Tracker:
    def __init__(self, folder=DATA):
        self.dir, self.r, self.seen = folder, Ratings(locked()), set()
        rows = list(csv.DictReader(gzip.open(os.path.join(HERE, "past.csv.gz"), "rt")))
        self.new = self.read("games.csv")
        for g in sorted(rows + self.new, key=lambda g: g["start"]):
            self.learn(g)
        self.bets = self.read("bets.csv")
        self.looked = {b["slug"] for b in self.bets}
        self.stats = {"looked": 0, "priced": 0, "no_book": 0}
        try:
            self.stats.update(json.load(open(os.path.join(folder, "report.json")))["looks"])
        except (OSError, ValueError, KeyError):
            pass

    def read(self, f):
        p = os.path.join(self.dir, f)
        return list(csv.DictReader(open(p))) if os.path.exists(p) else []

    def learn(self, g):
        if g["slug"] not in self.seen:
            self.seen.add(g["slug"])
            self.r.add(g["lg"], g["pa"], g["pb"], int(g["a"]), int(g["b"]))
            return True

    def results(self, evs):
        done = {v["slug"]: final(v) for v in evs}
        for v in sorted(evs, key=lambda v: v.get("startTime") or ""):
            k, f = parse(v), done[v["slug"]]
            if k and f:
                g = dict(zip(GAMES, [v["startTime"], v["slug"], *k, *f]))
                if self.learn(g):
                    self.new.append(g)
        for b in self.bets:
            if b["status"] == "open":
                f = done.get(b["slug"])
                if f:
                    won, x = grade(b, f)
                    b.update(status="done", won=int(won), profit=round(x, 4), profit_conf=round(x * float(b["size_conf"]), 4))
                elif now() - when(b["start"]) > timedelta(hours=8):
                    b["status"] = "void"

    def upcoming(self, evs, t=None):
        t = t or now()
        for v in evs:
            k, left = parse(v), (when(v["startTime"]) - t).total_seconds()
            if not k or v["slug"] in self.looked or v.get("live") or not 120 <= left <= 480 or self.r.games(*k) < MIN_GAMES:
                continue
            ms = [m["slug"] for m in v.get("markets") or [] if m.get("sportsMarketType") == "efootball_team_full_time_winner"]
            if len(ms) != 3 or not ms[1].endswith("-draw"):
                continue
            self.looked.add(v["slug"])
            self.stats["looked"] += 1
            books = [levels(get(f"markets/{m}/book")) for m in ms]
            if not any(a and b for a, b in books):
                self.stats["no_book"] += 1
                continue
            self.stats["priced"] += 1
            ch = self.r.chances(*k)
            for rule in RULES:
                b = pick(rule, ch, books)
                if b:
                    e, w, side, seen, p, sh, mc, mid = b
                    self.bets.append(dict(zip(COLS, [now().isoformat(timespec="seconds"), v["startTime"], v["slug"], v["title"][10:], rule, w, side, ms[w], seen, round(p, 4), round(sh, 2), round(mc, 4), round(mid, 4), round(e, 4), self.r.games(*k), "open", "", "", round(conf(mc, p), 3), ""])))
                    print(rule, v["title"][10:], side, ("first", "draw", "second")[w], f"{p:.3f} chance {mc:.3f}", flush=True)

    def report(self):
        out = {"updated": int(time.time()), "since": "2027-01-01T23:25:00+00:00", "looks": self.stats, "games": len(self.seen)}
        for rule in RULES:
            d = [b for b in self.bets if b["rule"] == rule and b["status"] == "done"]
            s = lambda c: round(sum(float(b[c]) for b in d), 2)
            out[rule] = {"bets": len(d), "won": sum(int(b["won"]) for b in d), "profit": s("profit"), "conf": s("profit_conf"), "conf_staked": s("size_conf"),
                         "open": sum(b["rule"] == rule and b["status"] == "open" for b in self.bets)}
        return out

    def save(self):
        os.makedirs(self.dir, exist_ok=True)
        for f, cols, rows in (("bets.csv", COLS, self.bets), ("games.csv", GAMES, self.new)):
            with open(os.path.join(self.dir, f), "w", newline="") as h:
                w = csv.DictWriter(h, cols)
                w.writeheader()
                w.writerows(rows)
        json.dump(self.report(), open(os.path.join(self.dir, "report.json"), "w"))


def push():
    git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True)
    git("add", "esoccer/data")
    if git("diff", "--cached", "--quiet").returncode:
        git("commit", "-qm", "eSoccer ratings (paper): save")
    for _ in range(6):
        if git("push", "-q").returncode == 0:
            return True
        time.sleep(3)
        git("pull", "-q", "--rebase")
    print("couldn't push", flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--minutes", type=float, default=330)
    a.add_argument("--once", action="store_true")
    a.add_argument("--push", action="store_true")
    a = a.parse_args()
    t, end, saved, first = Tracker(), time.time() + a.minutes * 60, 0, True
    while True:
        last = max((g["start"] for g in t.new), default="2026-12-31T00:00:00Z") if first else iso(now() - timedelta(hours=3))
        oldest = min([when(last) - timedelta(hours=6)] + [when(b["start"]) for b in t.bets if b["status"] == "open"])
        done = events(closed="true", startTimeMin=iso(oldest))
        if done is not None:
            t.results(done)
            first = False
        nxt = None if first else events(closed="false", startTimeMin=iso(now() + timedelta(minutes=1)), startTimeMax=iso(now() + timedelta(minutes=9)))
        t.upcoming(nxt or [])
        if a.once or time.time() > end or time.time() - saved > 1500:
            t.save()
            saved = time.time()
            print(json.dumps(t.report()), flush=True)
            if a.push:
                push()
        if a.once or time.time() > end:
            return
        time.sleep(120)


if __name__ == "__main__":
    main()
