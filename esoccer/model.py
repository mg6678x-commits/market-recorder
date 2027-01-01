"""Rates every eSoccer gamer from past results only (no prices): goals scored and allowed, updated after each game."""
import json, math, os, re
from collections import defaultdict
HERE = os.path.dirname(os.path.abspath(__file__))
TITLE, SCORE = re.compile(r"eBattles: (.+?) \(([^)]+)\) vs\. (.+?) \(([^)]+)\)"), re.compile(r"(\d+)-(\d+)$")
LEAGUE_K, CAP = .002, 13
FACT = [math.factorial(i) for i in range(CAP)]


class Ratings:
    def __init__(self, cal=None, k=.0045):
        self.a, self.b, self.n = defaultdict(float), defaultdict(float), defaultdict(int)
        self.m = defaultdict(lambda: math.log(1.6))
        self.cal, self.k = cal, (cal or {}).get("k", k)

    def goals(self, lg, p, q):
        p, q, m = (lg, p), (lg, q), self.m[lg]
        return math.exp(m + self.a[p] - self.b[q]), math.exp(m + self.a[q] - self.b[p])

    def add(self, lg, p, q, x, y):
        la, lb = self.goals(lg, p, q)
        p, q, ea, eb = (lg, p), (lg, q), x - la, y - lb
        kp, kq = (self.k * (1 + 6 / (1 + self.n[z] / 4)) for z in (p, q))
        self.a[p] += kp * ea
        self.b[q] -= kq * ea
        self.a[q] += kq * eb
        self.b[p] -= kp * eb
        self.m[lg] += LEAGUE_K * (ea + eb)
        self.n[p] += 1
        self.n[q] += 1

    def games(self, lg, p, q):
        return min(self.n[(lg, p)], self.n[(lg, q)])

    def chances(self, lg, p, q):
        """First player wins, draw, second player wins."""
        la, lb = self.goals(lg, p, q)
        P, Q = ([math.exp(-l) * l ** i / FACT[i] for i in range(CAP)] for l in (la, lb))
        raw = [sum(P[i] * Q[j] for i in range(CAP) for j in range(CAP) if (i > j, i == j, i < j)[w]) for w in range(3)]
        if not self.cal:
            return raw
        x = [math.log(raw[0] / raw[1]), math.log(raw[2] / raw[1]), math.log(raw[0] / raw[2]) ** 2, la + lb]
        z = [c0 + sum(c * v for c, v in zip(cs, x)) for c0, cs in zip(self.cal["base"], self.cal["coef"])]
        top = max(z)
        e = [math.exp(v - top) for v in z]
        return [v / sum(e) for v in e]


def parse(ev):
    """(league, player 1, player 2) from an event's title, or None."""
    m = TITLE.match(ev.get("title") or "")
    return (ev["slug"].split("-")[0], m[2], m[4]) if m else None


def final(ev):
    """Goals once the game is over, or None."""
    s = ev.get("eventState") or {}
    m = SCORE.match(s.get("score") or "")
    return (int(m[1]), int(m[2])) if m and s.get("period") == "FT" else None


def locked():
    return json.load(open(os.path.join(HERE, "model.json")))
