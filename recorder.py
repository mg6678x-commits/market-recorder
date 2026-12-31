"""Records every open Polymarket US market: prices, sizes near the start, and final results.
Record only: no orders, no keys. Files (all gzipped csv, a new file per save so nothing is rewritten):
  data/markets/   one row per market the first time it is seen (type, category, start, fee rate...)
  data/prices/    ts, market, bid, ask  - only when the price changed (every market once per shift)
  data/sizes/     ts, market, bid, bid_qty, ask, ask_qty  - markets about to start or end
  data/results/   market, settlement (1 = Yes / first side won, 0 = lost), time we saw it
"""
import csv, glob, gzip, io, json, os, random, signal, subprocess, sys, time
from datetime import datetime, timezone

import requests

G = "https://gateway.polymarket.us/v1"
SCAN_EVERY, SAVE_EVERY, SIZE_MAX, SETTLE_MAX = 600, 1800, 150, 250
COLS = {
    "markets": ["first_seen", "market", "event", "category", "subcategory", "type", "event_title", "title",
                "outcomes", "start", "end", "fee", "tags"],
    "prices": ["ts", "market", "bid", "ask"],
    "sizes": ["ts", "market", "bid", "bid_qty", "ask", "ask_qty"],
    "results": ["market", "settlement", "seen_at"],
}
S = requests.Session()
S.headers["User-Agent"] = "market-recorder (record only)"


def log(*a):
    print(f"{datetime.now(timezone.utc):%H:%M:%S}", *a, flush=True)


def get(path, **params):
    """JSON, {} for 'not found', None when the service can't be reached."""
    params["_"] = time.time_ns()  # answers are cached for up to 30 s without this
    for i in range(4):
        try:
            r = S.get(f"{G}/{path}", params=params, timeout=40)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return {}
        except (requests.RequestException, ValueError):
            pass
        time.sleep(3 * (i + 1))
    return None


def quote(q):
    v = (q or {}).get("value")
    return "" if v in (None, "") else f"{float(v):g}"


def epoch(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (AttributeError, TypeError, ValueError):
        return 0


class Recorder:
    def __init__(self, folder="data"):
        self.dir, self.buf = folder, {k: [] for k in COLS}
        self.known = {r["market"] for r in self.read("markets")}
        self.settled = {r["market"] for r in self.read("results")}
        self.last, self.tried, self.quit = {}, {}, False
        log(f"starting with {len(self.known)} known markets, {len(self.settled)} results")

    def read(self, kind):
        for f in sorted(glob.glob(f"{self.dir}/{kind}/*.csv.gz")):
            with gzip.open(f, "rt", newline="") as fh:
                yield from csv.DictReader(fh)

    def scan(self):
        """One pass over every open market. Returns {market: info}, or None if the pass was cut short."""
        seen, offset = {}, 0
        while not self.quit:
            d = get("events", limit=100, offset=offset, closed="false")
            if d is None:
                return None
            events = d.get("events") or []
            ts = int(time.time())
            for e in events:
                for m in e.get("markets") or []:
                    if m.get("closed") or not m.get("slug"):
                        continue
                    self.add(ts, e, m, seen)
            if len(events) < 100:
                return seen
            offset += 100
        return None

    def add(self, ts, e, m, seen):
        slug, bid, ask = m["slug"], quote(m.get("bestBidQuote")), quote(m.get("bestAskQuote"))
        start = m.get("gameStartTime") or e.get("startDate") or ""
        seen[slug] = dict(cat=e.get("category") or "", type=m.get("sportsMarketType") or m.get("marketType") or "",
                          start=epoch(start), end=epoch(m.get("endDate")), two=bool(bid and ask))
        if slug not in self.known:
            self.known.add(slug)
            self.buf["markets"].append([
                ts, slug, e.get("slug", ""), e.get("category", ""), m.get("eventSubcategory", ""), seen[slug]["type"],
                (e.get("title") or "")[:120], (m.get("titleShort") or m.get("title") or "")[:80], m.get("outcomes", ""),
                start, m.get("endDate", ""), m.get("feeCoefficient", ""),
                " ".join(t.get("slug", "") for t in e.get("tags") or [])[:120]])
        if self.last.get(slug) != (bid, ask):
            self.last[slug] = (bid, ask)
            self.buf["prices"].append([ts, slug, bid, ask])

    def sizes(self, seen):
        """How many shares are really for sale, for markets about to start (sports) or end (the rest)."""
        now, soon = time.time(), []
        for slug, x in seen.items():
            when = x["start"] if x["cat"] == "sports" and x["type"] != "futures" else x["end"]
            if x["two"] and 0 < when - now < 2700:
                soon.append((x["type"] != "moneyline", when, slug))
        for _, _, slug in sorted(soon)[:SIZE_MAX]:
            if self.quit:
                return
            md = (get(f"markets/{slug}/book") or {}).get("marketData") or {}
            side = lambda k, f: f(md.get(k) or [], key=lambda x: float(x["px"]["value"]), default=None)
            b, a = side("bids", max), side("offers", min)
            if b or a:
                self.buf["sizes"].append([int(time.time()), slug, quote(b["px"]) if b else "", b["qty"] if b else "",
                                          quote(a["px"]) if a else "", a["qty"] if a else ""])

    def results(self, seen):
        """Markets that were open before and are gone now: ask for the final result."""
        now, todo = time.time(), []
        for slug in self.known - self.settled - seen.keys():
            n, at = self.tried.get(slug, (0, 0))
            if now >= at:
                todo.append((n, slug))
        for n, slug in sorted(todo)[:SETTLE_MAX]:
            if self.quit:
                return
            d = get(f"markets/{slug}/settlement")
            v = (d or {}).get("settlement")
            if v is None:  # not settled yet: look again later, less and less often
                self.tried[slug] = (n + 1, now + min(6 * 3600, 900 * 2 ** n))
                continue
            self.settled.add(slug)
            self.buf["results"].append([slug, v, int(now)])

    def save(self):
        stamp, n = f"{datetime.now(timezone.utc):%Y-%m-%d_%H%M%S}", {}
        for kind, rows in self.buf.items():
            if not rows:
                continue
            os.makedirs(f"{self.dir}/{kind}", exist_ok=True)
            out = io.StringIO()
            w = csv.writer(out)
            w.writerow(COLS[kind])
            w.writerows(rows)
            path = f"{self.dir}/{kind}/{stamp}.csv.gz"
            with open(path + ".tmp", "wb") as f:
                f.write(gzip.compress(out.getvalue().encode(), 9))
            os.replace(path + ".tmp", path)
            n[kind] = len(rows)
            self.buf[kind] = []
        log("saved", n)
        self.push()

    def push(self):
        if os.environ.get("GIT_SYNC") != "1":
            return
        run = lambda *a: subprocess.run(["git", *a], capture_output=True, timeout=120).returncode
        try:
            run("add", self.dir)
            if run("diff", "--cached", "--quiet") != 0:
                run("commit", "-m", "recorder: save")
            for _ in range(5):
                if run("push") == 0:
                    return
                time.sleep(random.uniform(1, 5))
                run("pull", "--rebase")
            log("WARNING: couldn't save to GitHub, will retry with the next save")
        except subprocess.TimeoutExpired:
            log("WARNING: saving to GitHub timed out, will retry")

    def run(self, minutes):
        for s in (signal.SIGINT, signal.SIGTERM):
            signal.signal(s, lambda *_: setattr(self, "quit", True))
        end, next_save = time.time() + minutes * 60, time.time() + SAVE_EVERY
        while not self.quit and time.time() < end:
            t = time.time()
            seen = self.scan()
            if seen:
                self.sizes(seen)
                self.results(seen)
                log(f"{len(seen)} open markets, {len(self.buf['prices'])} price changes waiting, "
                    f"{len(self.settled)} results, took {time.time() - t:.0f}s")
            else:
                log("scan cut short, trying again")
            if time.time() >= next_save:
                next_save = time.time() + SAVE_EVERY
                self.save()
            while not self.quit and time.time() < min(end, t + SCAN_EVERY):
                time.sleep(1)
        self.save()


if __name__ == "__main__":
    Recorder().run(float(sys.argv[1]) if len(sys.argv) > 1 else 335)
