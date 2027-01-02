"""New tennis model, paper only. No orders, no keys.
Reads the live scores and prices the tennis bot saves, and keeps score of what this model would have bet.
Rules frozen Jan 1 2027, 1:30 PM ET, so every match after that is a real test:
  - the model learns each player's level today from the score (trained on 2023-25 results only)
  - first time in a match a side priced 50-95c has a 5%+ edge after the fee
  - bought at the next look (usually a minute later), only if it costs no more than 1c extra; otherwise it's a miss
  - one $1 bet a match, held to the end
A second version runs next to it from 2:00 PM ET with the same rules, plus how fast each event's courts play (court.py).
A third, picky version runs from 4:00 PM ET: only the player who just won set 1, only in the first games of set 2, only on hard
courts we know are hard (bigger events), and only when the edge is 5-8%.
"Lessons" is the locked version without the three spots where the first tennis bot lost almost all of its money: W15 events, W35
events, and bets made in set 3. It's a filter on the same bets, added Jan 1, 4:30 PM ET.
"Our own data" is the same rule from 5:00 PM ET with the model taught only on matches our own bot recorded (own.py, settings locked
in own.json), so it doesn't depend on anyone else's database.
"Opponent back from a break" is the locked version's bets where the other player hadn't played an event for 25-60 days (rust.py),
counted from Jan 1, 5:30 PM ET.
  python form/paper.py            update everything
  python form/paper.py 2026-12-13 test run from that day, prints only"""
import bisect, csv, io, json, os, random, re, sys, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import requests
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import court
import ideas
import own
import rust
from model import Model
RAW = "https://raw.githubusercontent.com/mg6678x-commits/tennis-bot/main/data/snapshots_{}.csv"
START, EDGE, LOW, HIGH, SLIP, SPREAD = "2027-01-01T18:30:00+00:00", .05, .5, .95, .0101, .12
START5 = "2027-01-01T22:30:00+00:00"
START4 = "2027-01-01T22:00:00+00:00"
START3, EDGE_MAX = "2027-01-01T21:00:00+00:00", .08
START2, STATS = "2027-01-01T19:00:00+00:00", "https://stats.tennismylife.org/data/"
MODELS = {"men": Model(.62, .055), "women": Model(.56, .055)}
COLS = ["time_utc", "slug", "match", "pick", "level", "tour", "group", "score", "prior", "seen", "price", "chance", "edge", "status", "won", "profit", "size_conf", "profit_conf"]
fee = lambda p: .0695 * p * (1 - p)
ep = lambda s: datetime.fromisoformat(s).timestamp()
words = lambda s: set(re.sub(r"[^a-z ]", " ", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()).split())


def get(url, **q):
    for i in range(5):
        try:
            r = requests.get(url, params=q, timeout=40)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 + 4 * i)
    raise SystemExit("can't reach " + url)          # a failed read must not look like "no matches"


def chance(tour, prior, score, model=None, memo={}):
    """Player 1's chance, or None if the score can't be read."""
    k = (tour, round(prior, 3), score, model and (model.base, model.sig))
    if k not in memo:
        z = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", score)][:3]
        done = [s for s in z if (max(s) >= 6 and abs(s[0] - s[1]) >= 2) or max(s) == 7]
        cur = z[-1] if len(z) > len(done) else (0, 0)
        ok = tour in MODELS and sum(cur) + len(done) > 0 and max(cur) <= 6 and len(done) < 3 and len(z) - len(done) <= 1
        memo[k] = (model or MODELS[tour]).chance(min(max(prior, .03), .97), done, cur) if ok else None
    return memo[k]


def after_set_1(r, side, edge):
    """The moment the picky version waits for: set 1 is over, at most one game played in set 2, and this player won set 1."""
    z = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", r["score"])]
    if not 1 <= len(z) <= 2 or len(z) == 2 and sum(z[1]) > 1:
        return False
    a, b = z[0]
    over = max(a, b) == 6 and abs(a - b) >= 2 or max(a, b) == 7
    return over and (a > b) == (side == "h") and edge <= EDGE_MAX


def unchanged(hit, t, looks):
    """A row is only saved when something changed. If the recorder looked again 50-100 seconds after the signal and saved nothing
    for this match, the price was still there, so the bet is bought at the price seen (fixed Jan 1, 5 PM ET; before that, such bets
    were judged by the next change, however much later it came)."""
    i = bisect.bisect_right(looks, hit["t"] + 50)
    if t - hit["t"] > 100 and i < len(looks) and looks[i] <= hit["t"] + 100:
        hit.update(price=hit["seen"], status="bought")
        return True
    return False


def signals(rows, start, pick_model=lambda r: None, allow=lambda r, side, edge: True):
    """First signal of each match, then what the next look would have cost."""
    by, looks = {}, set()
    for r in rows:
        by.setdefault(r["slug"], []).append(r)
        looks.add(ep(r["time_utc"]))
    looks = sorted(looks)
    for slug, g in by.items():
        g.sort(key=lambda r: r["time_utc"])
        hit = None
        for r in g:
            try:
                t, q = ep(r["time_utc"]), dict(h=(float(r["home_bid"]), float(r["home_ask"])), a=(float(r["away_bid"]), float(r["away_ask"])))
            except ValueError:
                continue
            if hit:
                if t <= hit["t"] or unchanged(hit, t, looks):
                    if hit["status"] == "bought":
                        break
                    continue
                now = q[hit["side"]][1] if t - hit["t"] < 600 else None
                hit.update(price=now, status="bought" if now is not None and now <= hit["seen"] + SLIP and now >= .03 else "gone")
                break
            if not r["prior_home"] or t < start:
                continue
            f = chance(r["tour"], float(r["prior_home"]), r["score"], pick_model(r))
            if f is None:
                continue
            for side, c in (("h", f), ("a", 1 - f)):
                b, a = q[side]
                if LOW <= a <= HIGH and b >= .01 and 0 <= a - b <= SPREAD and c - a - fee(a) > EDGE and allow(r, side, c - a - fee(a)):
                    p = float(r["prior_home"]) if side == "h" else 1 - float(r["prior_home"])
                    hit = dict(t=t, side=side, time_utc=r["time_utc"], slug=slug, match=f"{r['home']} vs {r['away']}", pick=r["home"] if side == "h" else r["away"], level=slug.split("-")[0],
                               tour=r["tour"], group="underdog ahead" if p < .45 else "favorite" if p > .55 else "even match", score=r["score"], prior=round(p, 3), seen=a, chance=round(c, 4), edge=round(c - a - fee(a), 4), status="wait", price=None)
                    break
        if hit:
            if hit["status"] == "wait":
                unchanged(hit, 9e9, looks)          # no newer row for this match yet
            if hit["status"] == "wait" and time.time() - hit["t"] > 3600:
                hit["status"] = "gone"
            yield hit


EARLY = set()                                       # graded when the match ended, before the official settlement; checked again later


def result(slug, official=False):
    """(names, winner's position), 'void' if it was refunded, None while it's being played. The official settlement comes 35-55
    minutes after the last point, so a match that has ended with one player at 99.5c+ counts right away (since Jan 1, 11 PM ET)."""
    d = get("https://gamma-api.polymarket.com/events", slug=slug)
    js = lambda v: json.loads(v) if isinstance(v, str) else v
    ev = ((d.json() if d else None) or [{}])[0]
    for m in ev.get("markets", []):
        if (m.get("sportsMarketType") or "").lower() == "moneyline":
            names, prices = js(m["outcomes"]), [float(x) for x in js(m["outcomePrices"])]
            if m.get("closed"):
                return settled(names, prices)
            if ev.get("ended") and max(prices) >= .995 and not official:
                EARLY.add(slug)
                return settled(names, prices)


def recheck(path, truth):
    """Matches graded early: once they're officially settled, keep the result or undo it so it's graded again."""
    try:
        with open(path) as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = []
    undo = set()
    for s in old:
        r = result(s, official=True)
        if r is None:
            EARLY.add(s)
        else:
            truth[s] = r
            undo.add(s)
    return undo


def settled(names, prices):
    return "void" if max(prices) < .99 else (names, prices.index(max(prices)))


def did_win(pick, res):
    """1 or 0. Names come as 'Kodai Abe' or 'Abe, Kodai', so match on shared words; None if that can't tell them apart."""
    hits = [len(words(x) & words(pick)) for x in res[0]]
    return None if hits[0] == hits[1] else int(hits.index(max(hits)) == res[1])


def grade(b):
    p = b["price"]
    per = (b["won"] - p - fee(p)) / p
    size = min(3, max(.25, (b["chance"] - p - fee(p)) / (1 - p) / .25))
    b.update(profit=round(per, 4), size_conf=round(size, 2), profit_conf=round(per * size, 4))


def spread(rows):
    g = {}
    for r in rows:
        g.setdefault(r["time_utc"][:10], []).append(float(r["profit"]))
    if len(g) < 5:
        return "too few days yet"
    g, rnd, z = list(g.values()), random.Random(1), []
    for _ in range(1000):
        s = [x for _ in g for x in rnd.choice(g)]
        z.append(100 * sum(s) / len(s))
    z.sort()
    return f"{z[50]:+.0f}% to {z[950]:+.0f}%"


def table(B):
    out = ["| | Bets | Won | Avg price | Profit | Return | Range |", "|---|---|---|---|---|---|---|"]
    for n, k in [("all", lambda r: 1)] + [(v, lambda r, v=v, c=c: r[c] == v) for c, v in (("tour", "men"), ("tour", "women"), ("group", "underdog ahead"), ("group", "even match"), ("group", "favorite"), ("level", "itf"), ("level", "utr"), ("level", "atp"), ("level", "wta"))]:
        g = [r for r in B if k(r)]
        if g:
            pl = sum(float(r["profit"]) for r in g)
            out.append(f"| {n} | {len(g)} | {100 * sum(float(r['won']) for r in g) / len(g):.0f}% | {sum(float(r['price']) for r in g) / len(g):.2f} | {pl:+.2f} | {100 * pl / len(g):+.1f}% | {spread(g)} |")
    return out


def days(a):
    d, out = datetime.fromtimestamp(a, timezone.utc).date(), []
    while d <= datetime.now(timezone.utc).date():
        x = get(RAW.format(d), _=int(time.time()))
        out += list(csv.DictReader(io.StringIO(x.text))) if x else []
        d += timedelta(days=1)
    return out


def courts(slugs):
    """Court speeds from our own finished matches, plus past serve stats for bigger events (kept in a cache folder, never saved here)."""
    res = list(csv.DictReader(io.StringIO(get(RAW.replace("snapshots_{}", "results")).text)))
    places = court.Places(f"{HERE}/places.json", get)
    places.fill([r["slug"] for r in res] + list(slugs))
    folder, files, y = os.environ.get("STATS_DIR", "/tmp/court_stats"), {}, datetime.now(timezone.utc).year
    os.makedirs(folder, exist_ok=True)
    for year in range(y - 3, y + 1):
        for k in ("", "_challenger", "_wta"):
            p = f"{folder}/{year}{k}.csv"
            if not os.path.exists(p):
                x = get(f"{STATS}{year}{k}.csv")
                with open(p, "w", encoding="utf-8") as f:
                    f.write(x.text if x and x.text.lstrip("\ufeff").startswith("tourney_id") else "")
            with open(p, encoding="utf-8") as f:
                files[f"{year}{k}"] = f.read()
    C = court.Courts(res, places.d, court.past_speeds({k: v for k, v in files.items() if v}))

    def pick_model(r):
        if r["tour"] not in MODELS:
            return None
        return court.model(C.base(r["time_utc"][:10], r["tour"], r["slug"].split("-")[0], places.d.get(r["slug"], ""))[0])
    hard = court.hard_courts({k: v for k, v in files.items() if v})
    is_hard = lambda r: r["slug"].split("-")[0] in ("atp", "wta") and (r["tour"], places.d.get(r["slug"], "").lower()) in hard
    return pick_model, is_hard


def event_levels(slugs, path):
    """W15, M25, ... from the event title, looked up once per match ('' for bigger events and UTR)."""
    d = json.load(open(path)) if path and os.path.exists(path) else {}

    def one(s):
        r = get("https://gamma-api.polymarket.com/events", slug=s)
        m = re.match(r"([MW]\d+)", ((r.json() if r else None) or [{}])[0].get("title") or "")
        return s, m[1] if m else ""
    with ThreadPoolExecutor(6) as p:
        d.update(p.map(one, [s for s in dict.fromkeys(slugs) if s not in d]))
    if path:
        json.dump(d, open(path, "w"), separators=(",", ":"), sort_keys=True)
    return d


def keeps_lessons(r, level):
    return level not in ("W15", "W35") and len(re.findall(r"\d+-\d+", r["score"])) < 3


def own_models():
    """Pick the model taught on our own matches for this kind of match."""
    d = json.load(open(f"{HERE}/own.json"))["groups"]
    m = {g: Model(v["base"], v["spread"]) for g, v in d.items()}
    return lambda r: m.get(own.group(r["tour"], r["slug"]))


def update(path, rows, start, pick_model, truth, allow=lambda r, side, edge: True, undo=()):
    old = []
    if path and os.path.exists(path):
        with open(path, newline="") as f:
            old = list(csv.DictReader(f))
    for r in old:
        for k in ("prior", "seen", "price", "chance", "edge", "won", "profit", "size_conf", "profit_conf"):
            r[k] = float(r[k]) if r[k] not in ("", None) else None
        if r["slug"] in undo and r["status"] in ("bought", "void"):
            r.update(status="bought", won=None, profit=None, size_conf=None, profit_conf=None)
    final = {r["slug"]: r for r in old if r["status"] in ("gone", "void") or r["won"] is not None}
    B = dict(final)
    for s in signals(rows, start, pick_model, allow):
        if s["slug"] not in final:
            B[s["slug"]] = s
    for s in old:                                   # older open ones stay until they settle
        B.setdefault(s["slug"], s)
    for b in B.values():
        if b["status"] != "bought" or b.get("won") is not None:
            continue
        if b["slug"] not in truth:
            truth[b["slug"]] = result(b["slug"])
        res = truth[b["slug"]]
        if res == "void":
            b["status"] = "void"
        elif res:
            b["won"] = did_win(b["pick"], res)
            if b["won"] is None:
                print("can't match the name:", b["slug"], b["pick"], res[0])
            else:
                grade(b)
    out = sorted(B.values(), key=lambda r: r["time_utc"])
    if path:
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, COLS, extrasaction="ignore")
            w.writeheader()
            w.writerows(out)
    return out


def main():
    test = len(sys.argv) > 1
    begin = ep(sys.argv[1] + "T00:00:00+00:00") if test else None
    start, start2 = begin or ep(START), begin or ep(START2)
    rows, truth, seen = days(begin or max(start, time.time() - 3 * 86400)), {}, set()
    if test:                                        # a copy of settled results speeds up test runs
        import pickle
        for slug, v in pickle.load(open("/tmp/tb/settle.pkl", "rb")).items():
            truth[slug] = settled(*v[:2]) if v[2] else None
    undo = set() if test else recheck(f"{HERE}/early.json", truth)
    L = update(None if test else f"{HERE}/bets.csv", rows, start, lambda r: None, truth, undo=undo)
    C = K = Z = O = OZ = B = None
    try:
        O = update(None if test else f"{HERE}/bets_own.csv", rows, begin or ep(START4), own_models(), truth, undo=undo)
    except (Exception, SystemExit) as e:
        print("own-data version skipped this time:", repr(e)[:200])
    try:
        lv = event_levels([r["slug"] for r in L + (O or [])], None if test else f"{HERE}/levels.json")
        Z = [r for r in L if keeps_lessons(r, lv[r["slug"]])]
        OZ = [r for r in O if keeps_lessons(r, lv[r["slug"]])] if O is not None else None
    except (Exception, SystemExit) as e:
        print("lessons version skipped this time:", repr(e)[:200])
    try:
        played = rust.Played(csv.DictReader(io.StringIO(get(RAW.replace("snapshots_{}", "results")).text)))
        B = [r for r in L if ep(r["time_utc"]) >= (begin or ep(START5)) and played.rusty_opponent(r, ep(r["time_utc"]))]
    except (Exception, SystemExit) as e:
        print("break version skipped this time:", repr(e)[:200])
    try:
        pick_model, is_hard = courts({r["slug"] for r in rows})
        C = update(None if test else f"{HERE}/bets_court.csv", rows, start2, pick_model, truth, undo=undo)
        K = update(None if test else f"{HERE}/bets_picky.csv", rows, begin or ep(START3), lambda r: None, truth, lambda r, side, edge: after_set_1(r, side, edge) and is_hard(r), undo=undo)
    except (Exception, SystemExit) as e:            # the extra version must never stop the main one
        print("extra versions skipped this time:", repr(e)[:200])
    done = lambda R: [r for r in R if r["status"] == "bought" and r.get("won") is not None]
    I = {}
    try:
        t0 = begin or ep(ideas.START)
        M = [r for r in (Z or []) if ep(r["time_utc"]) >= t0]
        two = [r for r in ideas.second_bets([r for r in (Z or []) if ep(r["time_utc"]) >= t0 - 6 * 3600], rows, chance, fee, ep, unchanged, SLIP, EDGE, LOW, HIGH) if ep(r["time_utc"]) >= t0]
        for r in done(two):
            grade(r)
        I = dict(second=two, set1=[r for r in M if ideas.after_set_1(r["score"])], even=[r for r in M if r["seen"] < .6], big=[r for r in M if r["edge"] >= .08])
    except (Exception, SystemExit) as e:
        print("ideas skipped this time:", repr(e)[:200])
    out = ["# New tennis model (paper, no orders)", ""]
    for name, R, since in (("Locked version", L, "1:30 PM"), ("Lessons from the first bot: no W15, W35 or set 3", Z, "1:30 PM"), ("Opponent back from a 4-8 week break", B, "5:30 PM"), ("Taught on our own data", O, "5:00 PM"), ("Our own data, no W15, W35 or set 3", OZ, "5:00 PM"), ("With court speed", C, "2:00 PM"), ("Picky: hard court, set-1 winner, 5-8% edge", K, "4:00 PM")):
        if R is None:
            continue
        D = done(R)
        gone, live = [r for r in R if r["status"] == "gone"], [r for r in R if r["status"] in ("bought", "wait") and r.get("won") is None]
        out += [f"## {name}", "", f"Since {'test run ' + sys.argv[1] if test else 'Jan 1 2027, ' + since + ' ET'}. $1 a bet, full fee. {len(R)} signals: {len(D)} finished, {len(live)} open, {len(gone)} got away.", ""] + (table(D) if D else ["No finished bets yet."])
        if D:
            conf, staked = sum(r["profit_conf"] for r in D), sum(r["size_conf"] for r in D)
            out += ["", f"Same bets sized by confidence: {conf:+.2f} on ${staked:.0f} ({100 * conf / staked:+.1f}%).", ""]
    if I:
        out += ["## Ideas on trial", "", f"Since {'test run ' + sys.argv[1] if test else 'Jan 1 2027, 6:00 PM ET'}. Rules in ideas.py, written down before these matches.", "", "| | Bets | Won | Profit | Return | Range |", "|---|---|---|---|---|---|"]
        for k, R in I.items():
            D2 = done(R)
            pl = sum(r["profit"] for r in D2)
            out.append(f"| {ideas.NAMES[k]} | {len(D2)} | {100 * sum(r['won'] for r in D2) / len(D2):.0f}% | {pl:+.2f} | {100 * pl / len(D2):+.1f}% | {spread(D2)} |" if D2 else f"| {ideas.NAMES[k]} | 0 | | | | |")
    print("\n".join(out))
    if test:
        return
    with open(f"{HERE}/SCOREBOARD.md", "w") as f:
        f.write("\n".join(out) + "\n")
    D, live = done(L), [r for r in L if r["status"] == "bought" and r.get("won") is None]
    row = lambda r: dict(time_utc=r["time_utc"], coin=r["pick"], side="to win", price=r["price"], won=r.get("won"), profit=r.get("profit"), chance=r["chance"])
    with open(f"{HERE}/early.json", "w") as f:
        json.dump(sorted(EARLY), f)
    part = lambda k: dict(bets=len(k), profit=round(sum(r["profit"] for r in k), 2), won=sum(r["won"] for r in k), conf=round(sum(r["profit_conf"] for r in k), 2), conf_staked=round(sum(r["size_conf"] for r in k), 2))
    full = lambda R: None if R is None else dict(**part(done(R)), open=sum(r["status"] in ("bought", "wait") and r.get("won") is None for r in R), missed=sum(r["status"] == "gone" for r in R))
    of = lambda k, v: full([r for r in L if r[k] == v])
    with open(f"{HERE}/app.json", "w") as f:
        json.dump(dict(updated=int(time.time()), since=START, signals=len(L), **part(D), staked=len(D), range=spread(D), all=full(L),
                       men=of("tour", "men"), women=of("tour", "women"), favorites=of("group", "favorite"), even=of("group", "even match"), dogs=of("group", "underdog ahead"),
                       court=full(C), picky=full(K), lessons=full(Z), rust=full(B), own=full(O), own_lessons=full(OZ),
                       ideas=[dict(name=ideas.NAMES[k], **full(R)) for k, R in I.items()], fills=[row(r) for r in D[-1500:]], open=[row(r) for r in live]), f)


if __name__ == "__main__":
    main()
