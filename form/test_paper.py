import paper as P


def snap(t, score, ha, aa, prior=.5, slug="utr-a-b-2027-01-02"):
    return dict(time_utc=f"2027-01-02T10:{t:02d}:00+00:00", slug=slug, tour="men", home="Abe, Kodai", away="Ryusei Hashimoto", score=score, home_ask=str(ha), away_ask=str(aa),
                home_bid=str(round(1 - aa, 2)), away_bid=str(round(1 - ha, 2)), prior_home=str(prior))


START = P.ep("2027-01-02T00:00:00+00:00")


def test_names_either_way_round():
    r = P.settled(["Kodai Abe", "Ryusei Hashimoto"], [1., 0.])
    assert P.did_win("Abe, Kodai", r) == 1 and P.did_win("Ryusei Hashimoto", r) == 0 and P.did_win("Nobody", r) is None
    assert P.settled(["A", "B"], [.5, .5]) == "void"


def test_buys_at_the_next_look_only_if_still_cheap():
    a = [snap(1, "6-4 0-0", .60, .41), snap(2, "6-4 0-0", .61, .40), snap(3, "6-4 1-0", .8, .21)]
    b = list(P.signals(a, START))
    assert len(b) == 1 and b[0]["status"] == "bought" and b[0]["seen"] == .60 and b[0]["price"] == .61 and b[0]["pick"] == "Abe, Kodai"
    a[1] = snap(2, "6-4 0-0", .63, .38)
    assert list(P.signals(a, START))[0]["status"] == "gone"


def test_no_bet_before_the_start_or_under_even_money():
    a = [snap(1, "6-4 0-0", .60, .41), snap(2, "6-4 0-0", .60, .41)]
    assert not list(P.signals(a, P.ep("2027-01-03T00:00:00+00:00")))
    assert not list(P.signals([snap(1, "4-6 0-0", .05, .96), snap(2, "4-6 0-0", .05, .96)], START))


def test_grading_takes_the_fee():
    b = dict(price=.6, won=1, chance=.7)
    P.grade(b)
    assert abs(b["profit"] - (1 - .6 - .0695 * .6 * .4) / .6) < 1e-4


def test_picky_waits_for_the_end_of_set_1():
    r = lambda s: dict(score=s)
    assert P.after_set_1(r("6-4 0-0"), "h", .06) and P.after_set_1(r("6-7 1-0"), "a", .06) and P.after_set_1(r("7-5"), "h", .06)
    assert not P.after_set_1(r("6-4 0-0"), "a", .06) and not P.after_set_1(r("6-4 2-0"), "h", .06) and not P.after_set_1(r("5-4"), "h", .06)
    assert not P.after_set_1(r("6-4 0-0"), "h", .09) and not P.after_set_1(r("6-4 3-6 0-0"), "h", .06)


def test_lessons_drop_the_three_weak_spots():
    r = lambda s: dict(score=s)
    assert P.keeps_lessons(r("6-4 2-1"), "M15") and P.keeps_lessons(r("3-2"), "") and P.keeps_lessons(r("6-4 2-1"), "W50")
    assert not P.keeps_lessons(r("6-4 2-1"), "W15") and not P.keeps_lessons(r("3-2"), "W35") and not P.keeps_lessons(r("6-4 2-6 1-0"), "M25")


def test_own_model_is_used_for_its_group():
    pick = P.own_models()
    a, b = pick(dict(tour="men", slug="utr-a-b")), pick(dict(tour="men", slug="itf-a-b"))
    assert a.sig > b.sig and pick(dict(tour="?", slug="itf-a-b")) is None
    assert P.chance("men", .5, "6-3", a) > P.chance("men", .5, "6-3", b) > P.chance("men", .5, "6-3")
    assert P.own.sets("6-3 4-6") == [(6, 3), (4, 6)] and P.own.sets("6-3 2-1") is None and P.own.sets("6-5 6-3") is None


def test_unchanged_price_counts_as_still_there():
    hit = dict(t=1000.0, seen=.6, status="wait", price=None)
    assert not P.unchanged(dict(hit), 1064, [1000, 1064])              # the match itself was saved a minute later: judge that row
    assert not P.unchanged(dict(hit), 1400, [1000, 1400])              # recorder silent: we don't know
    h = dict(hit)
    assert P.unchanged(h, 1400, [1000, 1065, 1400]) and h["price"] == .6 and h["status"] == "bought"


def test_time_away_skips_the_current_event():
    day = 86400.0
    p = P.rust.Played([], {"ann bo": [20700.0, 20741.0, 20742.0], "cy di": [20741.5]})
    assert abs(p.away("Bo, Ann", 20743 * day) - 41) < 1e-6            # last event ended day 20700, this one began day 20741
    assert p.away("Cy Di", 20743 * day) is None and p.away("New Player", 20743 * day) is None
    assert p.rusty_opponent(dict(match="Cy Di vs Ann Bo", pick="Cy Di"), 20743 * day)
    assert not p.rusty_opponent(dict(match="Cy Di vs Ann Bo", pick="Ann Bo"), 20743 * day)


def test_ideas():
    i = P.ideas
    assert i.after_set_1("6-4") and i.after_set_1("7-6 1-1") and not i.after_set_1("5-4") and not i.after_set_1("6-4 2-1") and not i.after_set_1("6-4 4-6 1-0")
    row = lambda m, ask, score="6-3 1-0": dict(slug="itf-a-b", time_utc=f"2027-01-02T10:{m:02d}:00+00:00", home="A", away="B", tour="men", prior_home="0.5", score=score, home_ask=str(ask), home_bid=str(round(ask - .01, 2)), away_ask=".4", away_bid=".3")
    L = [dict(slug="itf-a-b", time_utc="2027-01-02T10:00:00+00:00", pick="A", status="bought", won=1.0)]
    go = lambda *r: i.second_bets(L, list(r), P.chance, P.fee, P.ep, P.unchanged, P.SLIP, P.EDGE, P.LOW, P.HIGH)
    x = go(row(0, .6), row(10, .6), row(16, .6), row(17, .6)); assert len(x) == 1 and x[0]["status"] == "bought" and x[0]["price"] == .6 and x[0]["time_utc"][11:16] == "10:16"
    assert go(row(0, .6), row(16, .6), row(17, .7))[0]["status"] == "gone" and go(row(0, .6), row(16, .84), row(17, .84)) == []


def test_ended_match_counts_before_the_official_settlement(monkeypatch):
    ev = {"ended": True, "markets": [{"sportsMarketType": "moneyline", "closed": False, "outcomes": '["A", "B"]', "outcomePrices": '["0.0005", "0.9995"]'}]}
    monkeypatch.setattr(P, "get", lambda *a, **q: type("R", (), {"json": lambda self: [ev]})()); P.EARLY.clear()
    assert P.result("m") == (["A", "B"], 1) and P.EARLY == {"m"} and P.result("m", official=True) is None
    ev["ended"] = False; assert P.result("m") is None                                   # still being played
    ev["ended"] = True; ev["markets"][0]["outcomePrices"] = '["0.2", "0.8"]'; assert P.result("m") is None


def test_early_grade_is_checked_again(monkeypatch, tmp_path):
    import csv, json
    (tmp_path / "early.json").write_text('["m", "n"]'); P.EARLY.clear()
    monkeypatch.setattr(P, "result", lambda s, official=False: (["A", "B"], 0) if s == "m" else None); truth = {}
    assert P.recheck(str(tmp_path / "early.json"), truth) == {"m"} and P.EARLY == {"n"} and truth == {"m": (["A", "B"], 0)}
    b = dict.fromkeys(P.COLS, ""); b.update(time_utc="2027-01-02T00:00:00+00:00", slug="m", pick="A", price="0.5", chance="0.6", status="bought", won="0.0", profit="-1.0", size_conf="1", profit_conf="-1")
    with open(tmp_path / "b.csv", "w", newline="") as f:
        w = csv.DictWriter(f, P.COLS); w.writeheader(); w.writerow(b)
    monkeypatch.setattr(P, "signals", lambda *a, **k: []); out = P.update(str(tmp_path / "b.csv"), [], 0, None, truth, undo={"m"})
    assert out[0]["won"] == 1 and out[0]["profit"] > .9                                 # the early grade was wrong, now fixed
