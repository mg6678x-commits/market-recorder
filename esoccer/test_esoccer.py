import csv, gzip, os, sys
from datetime import datetime, timedelta, timezone
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paper
from model import Ratings, final, locked, parse

EV = {"slug": "ebfwca-bra-fra-2027-01-01-dh7", "title": "eBattles: Brazil (curuza) vs. France (kir.man)", "startTime": "2027-01-01T23:32:00Z"}


def test_reads_names_and_scores():
    assert parse(EV) == ("ebfwca", "curuza", "kir.man") and parse({"slug": "x", "title": "A vs. B"}) is None
    assert final({"eventState": {"score": "3-2", "period": "FT"}}) == (3, 2)
    assert final({"eventState": {"score": "3-2", "period": "2H"}}) is None and final({}) is None


def test_better_gamer_gets_a_higher_chance_and_chances_add_up():
    r = Ratings(locked())
    for i in range(60):
        r.add("L", "good", "bad", 5, 2)
    c, d = r.chances("L", "good", "bad"), r.chances("L", "bad", "good")
    assert abs(sum(c) - 1) < 1e-9 and c[0] > .6 > .2 > c[2] and abs(c[0] - d[2]) < .06
    assert r.games("L", "good", "new") == 0


def test_fill_walks_the_real_offers():
    yes, no = paper.levels({"marketData": {"bids": [{"px": {"value": "0.28"}, "qty": "0.02"}, {"px": {"value": "0.11"}, "qty": "250"}], "offers": [{"px": {"value": "0.40"}, "qty": "5"}, {"px": {"value": "0.50"}, "qty": "100"}]}})
    assert yes == [(.4, 5), (.5, 100)] and no == [(.72, .02), (.89, 250)]
    p, sh = paper.fill(yes, 5)                     # $2 at 40c, $3 at 50c
    assert abs(sh - 11) < 1e-9 and abs(p - 5 / 11) < 1e-9
    assert paper.fill([(.4, 5)], 5) is None


def test_pick_takes_the_biggest_edge_after_the_fee():
    deep = lambda ask, bid: ([(ask, 1000)], [(round(1 - bid, 4), 1000)])
    b = paper.pick("ratings", [.60, .15, .25], [deep(.50, .48), deep(.20, .18), deep(.34, .32)])
    assert b[1:3] == (0, "yes") and abs(b[0] - (.10 - .0695 * .25)) < 1e-9
    assert paper.pick("ratings", [.5, .2, .3], [deep(.50, .48), deep(.20, .18), deep(.34, .32)]) is None
    assert paper.pick("ratings", [.1, .2, .7], [deep(.50, .48), ([], []), deep(.68, .66)])[1:3] == (0, "no")
    assert paper.pick("ratings", [.9, .05, .05], [([(.5, 1)], [(.5, 1)])] * 3) is None      # not enough on offer


def test_grading():
    b = {"pick": "0", "side": "yes", "price": "0.5"}
    won, x = paper.grade(b, (3, 2))
    assert won and abs(x - (.5 - .0695 * .25) / .5) < 1e-9
    assert not paper.grade(b, (2, 2))[0] and paper.grade({**b, "pick": 1}, (2, 2))[0] and paper.grade({**b, "side": "no"}, (2, 2))[0]


def test_bets_once_just_before_the_start_then_grades(tmp_path, monkeypatch):
    ms = ["atc-g-bra", "atc-g-draw", "atc-g-fra"]
    t0 = datetime.now(timezone.utc)
    ev = {**EV, "slug": "ebfwca-new", "startTime": paper.iso(t0 + timedelta(minutes=5)), "live": False, "markets": [{"slug": m, "sportsMarketType": "efootball_team_full_time_winner"} for m in ms]}
    book = {"marketData": {"bids": [{"px": {"value": "0.08"}, "qty": "900"}], "offers": [{"px": {"value": "0.10"}, "qty": "900"}]}}
    monkeypatch.setattr(paper, "get", lambda path, **q: book)
    t = paper.Tracker(str(tmp_path))
    for i in range(12):
        t.r.add("ebfwca", "curuza", "kir.man", 3, 3)
    t.upcoming([ev], t0 - timedelta(minutes=30))
    assert not t.bets                              # too early
    t.upcoming([ev])
    t.upcoming([ev])
    assert sorted(b["rule"] for b in t.bets) == ["blend", "ratings"]
    t.save()
    t = paper.Tracker(str(tmp_path))
    t.upcoming([ev])
    assert len(t.bets) == 2
    t.results([{**ev, "eventState": {"score": "4-1", "period": "FT"}}])
    t.save()
    r = paper.Tracker(str(tmp_path)).report()
    assert r["ratings"]["bets"] == 1 and r["ratings"]["open"] == 0 and r["ratings"]["won"] == (str(t.bets[0]["pick"]) == "0")
    assert len(paper.Tracker(str(tmp_path)).new) == 1


def test_same_numbers_as_the_research():
    """The live code gives the chances the past test used."""
    want = os.path.join(HERE, "check.csv")
    want = {r["slug"]: [float(r[k]) for k in ("h", "d", "a")] for r in csv.DictReader(open(want))}
    r, n = Ratings(locked()), 0
    for g in csv.DictReader(gzip.open(os.path.join(HERE, "past.csv.gz"), "rt")):
        if g["slug"] in want:
            assert all(abs(x - y) < 1e-4 for x, y in zip(r.chances(g["lg"], g["pa"], g["pb"]), want[g["slug"]]))
            n += 1
        r.add(g["lg"], g["pa"], g["pb"], int(g["a"]), int(g["b"]))
    assert n == len(want) > 20
