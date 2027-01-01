import csv, json, math
import bot as b

def feed(n=3000, px=100., wob=.02):
    f = b.Feed("btc"); f.t0 = 0; f.p = [px + wob * math.sin(i / 3) for i in range(n)]; return f
def test_add_fills_missing_seconds_and_updates_the_last():
    f = b.Feed("btc"); f.add([[1000, 0, 0, 0, "5"], [3000, 0, 0, 0, "7"]]); assert f.p == [5., 5., 7.]
    f.add([[3000, 0, 0, 0, "8"], [4000, 0, 0, 0, "9"]]); assert f.p == [5., 5., 8., 9.]
def test_anchor_is_gap_to_60s_average():
    f = feed(wob=0); f.anchor(103., 2000); assert abs(f.gap[-1] - 3) < 1e-9
def test_chance_knows_what_is_already_locked_in():
    f = feed(wob=.02); f.gap.append(0.)
    f.p = f.p[:2950] + [101.] * 50                       # the last 50 seconds traded higher
    assert f.chance(3001, 100.5) > .97                   # 50 of 60 seconds are in, average about 100.8
    assert f.chance(3001, 100.95) < .1
    assert f.chance(3001 + 200, 101.) < .6
def test_no_chance_without_history(): assert feed(500).chance(600, 100) is None
def test_decide():
    assert b.decide(.60, .62, .62, 40, .06) is None or b.decide(.60, .62, .62, 40, .06)[3] > b.EDGE
    d = b.decide(.60, .62, .97, 40, .06); assert d[0] == "Up" and d[1] == .62 and d[3] > .03
    d = b.decide(.60, .62, .02, 40, .06); assert d[0] == "Down" and d[1] == .40
    assert b.decide(.60, .70, .97, 40, .06) is None and b.decide(.60, .62, .97, 61, .06) is None and b.decide(0, .62, .97, 40, .9) is None
def test_settle_report(tmp_path, monkeypatch):
    monkeypatch.setattr(b, "HERE", str(tmp_path)); x = b.Bot()
    k = dict(time_utc="2027-01-01T10:00:00", coin="btc", seconds_left=40, seen=.5, price=.5, chance=.62, edge=.1, end=1)
    x.state["open"] = [dict(k, market="a", side="Up", status="bought"), dict(k, market="a", side="Down", status="bought"), dict(k, market="a", side="Up", status="gone"), dict(k, market="z", side="Up", status="bought")]
    monkeypatch.setattr(b, "get", lambda u, **q: {"settlement": 1} if "/a/" in u else None); x.settle()
    r = list(csv.DictReader(open(tmp_path / "bets.csv"))); f = .0695 * .25
    assert abs(float(r[0]["profit"]) - (.5 - f) / .5) < 1e-3 and abs(float(r[1]["profit"]) + (.5 + f) / .5) < 1e-3 and r[2]["profit"] == ""
    x.save(); j = json.load(open(tmp_path / "app.json")); assert j["bets"] == 2 and j["signals"] == 3 and len(j["open"]) == 1
def test_no_way_to_order():
    s = open(b.__file__).read(); assert ".post(" not in s and "SECRET" not in s and "KEY" not in s.replace("no keys", "")
