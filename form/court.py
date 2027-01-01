"""How fast each event plays, worked out from our own recorded scores (fast courts = more holds, closer sets, more tiebreaks).
Only matches finished on earlier days count, and small events stay near their tour's average until there is enough data."""
import csv, io, json, os, re, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from model import Model
GRID, SIG = [round(x, 2) for x in np.arange(.48, .731, .01)], .055
AVG = {"men": .62, "women": .56}
M = {}


def model(b):
    b = round(min(max(b, GRID[0]), GRID[-1]), 2)
    if b not in M:
        M[b] = Model(b, SIG)
    return M[b]


def place_of(event):
    t, d = event.get("title") or "", event.get("description") or ""
    if t.startswith("UTR"):
        m = re.search(r"in the (UTR .+?)(?: (?:Men|Women|Mixed|[MW])\b[^,]*)?, originally", d)
        return re.sub(r"\s*\d+$", "", m[1]) if m else "UTR"
    p = t.split(":")[0].split(",")[0]
    p = re.sub(r"^(?:[MW]\d+\+?H?)\s+|\s+\d+$", "", p)
    return re.sub(r"\s+(?:International|Open|Masters|Championships|Classic|Cup)$", "", p).strip() if ":" in t else ""


class Places:
    """match -> event name, looked up once and remembered."""

    def __init__(self, path, get):
        self.path, self.get = path, get
        self.d = json.load(open(path)) if path and os.path.exists(path) else {}

    def fill(self, slugs):
        todo = [s for s in dict.fromkeys(slugs) if s not in self.d]

        def one(s):
            r = self.get("https://gamma-api.polymarket.com/events", slug=s)
            e = r.json() if r else []
            return s, place_of(e[0]) if e else ""
        with ThreadPoolExecutor(6) as p:
            self.d.update(p.map(one, todo))
        if todo and self.path:
            json.dump(self.d, open(self.path, "w"), separators=(",", ":"), sort_keys=True)


class Courts:
    def __init__(self, results, places, past=None):
        self.rows, self.memo, self.past, seen = [], {}, past or {}, set()
        for r in results:
            z = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", r["final_score"])]
            ok = len(z) in (2, 3) and all(max(s) in (6, 7) and (abs(s[0] - s[1]) >= 2 and max(s) == 6 or max(s) == 7 and min(s) in (5, 6)) for s in z)
            if not ok or not r["prior_home"] or r["slug"] in seen or r["tour"] not in AVG:
                continue
            seen.add(r["slug"])
            self.rows.append((r["time_utc"][:10], r["tour"], r["slug"].split("-")[0], places.get(r["slug"], ""), self.fit(float(r["prior_home"]), z)))

    def fit(self, p, z):
        out = []
        for b in GRID:
            m = model(b)
            w = m.prior(min(max(p, .03), .97)).copy()
            for s in z:
                w = w * m.like(*s)
            out.append(np.log(max(w.sum(), 1e-12)))
        return np.array(out)

    def level(self, day, keep, mid, wide):
        x = [r[4] for r in self.rows if r[0] < day and keep(r)]
        g = np.array(GRID)
        w = -.5 * ((g - mid) / wide) ** 2 + (sum(x) if x else 0)
        w = np.exp(w - w.max())
        return float((w * g).sum() / w.sum()), len(x)

    def base(self, day, tour, level, place):
        """Serve points won on this court: the tour's usual level plus how this event differs from its own tour.
        Uses past serve stats for bigger events (self.past) and our own scores from days before `day` for the rest."""
        k = (day, tour, level, place)
        if k not in self.memo:
            shift, n = 0., 0
            p = self.past.get((tour, place.lower())) if place else None
            if level in ("atp", "wta") and p:
                shift, n = p
            elif place:
                mid, _ = self.level(day, lambda r: r[1] == tour and r[2] == level, AVG[tour], .05)
                at, n = self.level(day, lambda r: r[1] == tour and r[2] == level and r[3] == place, mid, .02)
                shift = at - mid
            self.memo[k] = (AVG[tour] + shift, n)
        return self.memo[k]


def past_speeds(files):
    """Serve points won at each bigger event compared with its tour that year, from match stats (not stored in this repo)."""
    s, out = {}, {}
    num = lambda x: float(x) if x not in (None, "") else 0.
    for name, text in files.items():
        tour, year = "women" if "wta" in name else "men", name[:4]
        kind = name[4:]
        for r in csv.DictReader(io.StringIO(text.lstrip("\ufeff"))):
            pts = num(r.get("w_svpt")) + num(r.get("l_svpt"))
            if pts > 40:
                won = sum(num(r.get(c)) for c in ("w_1stWon", "w_2ndWon", "l_1stWon", "l_2ndWon"))
                s.setdefault((kind, year, tour), []).append((re.sub(r"\s*\d+$", "", r["tourney_name"]).lower(), r.get("surface"), won / pts))
    for (kind, year, tour), v in s.items():
        avg = sum(x[2] for x in v) / len(v)
        for p, surf, x in v:
            a = out.setdefault((tour, p), [0., 0])
            a[0] += x - avg
            a[1] += 1
    return {k: (a / (n + 12), n) for k, (a, n) in out.items()}


def hard_courts(files):
    """(tour, event) pairs whose latest edition in the match stats was on hard court."""
    last = {}
    for name in sorted(files):                     # oldest year first, so the newest one wins
        for r in csv.DictReader(io.StringIO(files[name].lstrip("\ufeff"))):
            k = ("women" if "wta" in name else "men", re.sub(r"\s*\d+$", "", r["tourney_name"]).lower())
            if r.get("tourney_date", "") >= last.get(k, ("", ""))[0]:
                last[k] = (r.get("tourney_date", ""), r.get("surface"))
    return {k for k, v in last.items() if v[1] == "Hard"}
