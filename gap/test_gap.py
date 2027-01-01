import csv, json
import pytest
import gap as g

def mk(): return g.Market("m-x", "doge", 1000)
def look(m, now, bid=.40, ask=.55, last=.5, traded=100, move=0.0): return m.look(now, bid, ask, last, traded, move)

def test_posts_both_sides_one_cent_in_front():
    m = mk(); f, p = look(m, 800); assert not f and p == ["wide", "wide"]
    assert m.offers["Up"]["price"] == .41 and m.offers["Down"]["price"] == .46
def test_small_gap_posts_nothing_and_5_to_10_is_narrow():
    m = mk(); assert look(m, 800, .50, .54)[1] == []
    assert look(m, 802, .50, .56)[1] == ["narrow", "narrow"]
def test_trade_at_our_price_fills_only_what_traded():
    m = mk(); look(m, 800); f, _ = look(m, 802, last=.40, traded=103)
    assert [(x["side"], x["shares"], x["how"]) for x in f] == [("Up", 3, "traded")]
    f, _ = look(m, 804, last=.40, traded=110); assert f[0]["shares"] == 2 and "Up" in m.offers
def test_trade_at_a_better_price_is_not_ours():
    m = mk(); look(m, 800); assert look(m, 802, last=.45, traded=120)[0] == []
def test_old_trade_price_without_new_shares_is_not_a_fill():
    m = mk(); look(m, 800, last=.30); assert look(m, 802, last=.30)[0] == []
def test_first_look_never_counts_earlier_trades():
    m = mk(); assert look(m, 800, last=.10, traded=500)[0] == []
def test_down_side_fill():
    m = mk(); look(m, 800); f, _ = look(m, 802, last=.55, traded=101)
    assert [(x["side"], x["price"], x["shares"]) for x in f] == [("Down", .46, 1)]
def test_crossed_fills_everything():
    m = mk(); look(m, 800); f, _ = look(m, 802, .30, .41)
    assert f[0]["how"] == "crossed" and f[0]["shares"] == 5
def test_taking_an_offer_down_takes_one_more_look():
    m = mk(); look(m, 800); look(m, 802, move=-2); assert m.offers["Up"]["stop"]
    f, _ = look(m, 804, .30, .41, move=-2); assert f and f[0]["side"] == "Up"      # too slow: still filled
    m = mk(); look(m, 800); look(m, 802, move=-2); look(m, 804, move=-2); assert "Up" not in m.offers
def test_no_offers_late_or_without_coin_price():
    m = mk(); assert look(m, 985)[1] == [] and look(m, 800, move=None)[1] == []
def test_at_most_two_filled_offers_a_side():
    m = mk(); t, n = 800, 100
    for _ in range(12):
        n += 9; look(m, t, last=.40, traded=n); t += 2
    assert m.filled["Up"] == 2 and "Up" not in m.offers
def test_settle_and_report(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "HERE", str(tmp_path)); b = g.Bot()
    base = dict(coin="doge", band="wide", shares=5, how="traded", gap=.12, seconds_left=99, end=1, time_utc="t")
    b.state["open"] = [dict(base, market="a", side="Up", price=.4), dict(base, market="b", side="Down", price=.4), dict(base, market="c", side="Up", price=.4)]
    b.state["offers"] = {"doge wide": 9}
    monkeypatch.setattr(g, "get", lambda p, **k: {"settlement": 1} if "/a/" in p or "/b/" in p else None)
    b.settle(); r = list(csv.DictReader(open(tmp_path / "fills.csv")))
    assert [float(x["profit"]) for x in r] == [3.0, -2.0] and [x["market"] for x in b.state["open"]] == ["c"]
    b.save(); assert "| doge | 9 | 2 | 10 | +1.00 | +10.0c |" in open(tmp_path / "SCOREBOARD.md").read()
    assert g.Bot().state["open"][0]["market"] == "c"
    j = json.load(open(tmp_path / "app.json")); assert j["totals"]["wide"]["doge"] == dict(offers=9, fills=2, shares=10.0, profit=1.0, range="") and len(j["fills"]) == 2 and len(j["open"]) == 1
def test_no_way_to_order():
    src = open(g.__file__).read(); assert ".post(" not in src and "SECRET" not in src and "PRIVATE" not in src
