"""How long a player has been away. Found Jan 1 2027: when the player who lost set 1 hadn't played an event for about 4-8 weeks, the other
player went on to win more often than both the model and the market said (2026 tour matches: 82.6% against a 78.1% price).
played.json = days each player finished a match (Kalshi's public match list to Jan 1 2027); newer matches come from our own results file."""
import json, os, re, unicodedata
from datetime import datetime
HERE = os.path.dirname(os.path.abspath(__file__))
LOW, HIGH, SAME_EVENT = 25, 60, 3.2


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return " ".join(sorted(re.sub(r"[^a-z ]", " ", s).split()))


class Played:
    def __init__(self, results=(), base=None):
        self.d = {k: list(v) for k, v in (base if base is not None else json.load(open(f"{HERE}/played.json"))).items()}
        for r in results:
            t = datetime.fromisoformat(r["time_utc"]).timestamp() / 86400
            for n in (r["home"], r["away"]):
                self.d.setdefault(norm(n), []).append(t)
        for v in self.d.values():
            v.sort()

    def away(self, name, t):
        """Days from the player's last earlier event to this one, or None if we've never seen them. t = unix seconds."""
        now = t / 86400
        h = [x for x in self.d.get(norm(name), []) if x < now - .04]
        while h and now - h[-1] < SAME_EVENT:           # matches of the event being played now
            now = h.pop()
        return now - h[-1] if h else None

    def rusty_opponent(self, r, t):
        a, b = r["match"].split(" vs ", 1)
        d = self.away(b if r["pick"] == a else a, t)
        return d is not None and LOW <= d <= HIGH
