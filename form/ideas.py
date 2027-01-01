"""Ideas written down on Jan 1 2027, 6 PM ET, before the matches that will judge them. All use the locked model and the "lessons" filter
(no W15, W35 or set 3), $1 a bet. They were found by looking back at Dec 13-Jan 1, so only matches after the start count.
  second    bet the same player again, once, if 15+ minutes later the price still looks 5%+ too cheap
  set1      only bets made when set 1 is over and at most 2 games of set 2 are played
  even      only bets at -105 to -150 (50-60c)
  big       only edges of 8% or more"""
import re
START = "2027-01-01T23:00:00+00:00"
NAMES = {"second": "Second bet on the same player", "set1": "Right after set 1", "even": "Close to even odds (-105 to -150)", "big": "Edge of 8% or more"}


def sets(score):
    return [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", score)]


def over(s):
    return max(s) >= 6 and abs(s[0] - s[1]) >= 2 or max(s) == 7


def after_set_1(score):
    z = sets(score)
    return len(z) in (1, 2) and over(z[0]) and (len(z) == 1 or sum(z[1]) <= 2)


def second_bets(L, rows, chance, fee, ep, unchanged, slip, edge, low, high):
    """The same player a second time. Bought like the first: at the next look, at most 1c worse."""
    by, looks, out = {}, sorted({ep(r["time_utc"]) for r in rows}), []
    for r in rows:
        by.setdefault(r["slug"], []).append(r)
    for b in L:
        if b["status"] != "bought" or b["slug"] not in by:
            continue
        g, first = sorted(by[b["slug"]], key=lambda r: r["time_utc"]), ep(b["time_utc"])
        side = "home" if g[0]["home"] == b["pick"] else "away"
        for i, r in enumerate(g):
            t = ep(r["time_utc"])
            if t < first + 900 or not r["prior_home"] or len(sets(r["score"])) > 2:
                continue
            try:
                a, bid = float(r[side + "_ask"]), float(r[side + "_bid"])
            except ValueError:
                continue
            c = chance(r["tour"], float(r["prior_home"]), r["score"])
            if c is None:
                continue
            c = c if side == "home" else 1 - c
            if not (low <= a <= high and 0 <= a - bid <= .12 and c - a - fee(a) > edge):
                continue
            n = dict(b, time_utc=r["time_utc"], score=r["score"], seen=a, chance=round(c, 4), edge=round(c - a - fee(a), 4), price=None, status="wait", won=None, profit=None, t=t)
            nx = g[i + 1] if i + 1 < len(g) else None
            if not unchanged(n, ep(nx["time_utc"]) if nx else 9e9, looks):
                if nx is None:
                    break
                try:
                    n["price"] = float(nx[side + "_ask"])
                except ValueError:
                    break
                n["status"] = "bought" if ep(nx["time_utc"]) - t < 600 and n["price"] <= a + slip else "gone"
            n["won"] = b.get("won")
            out.append(n)
            break
    return out
