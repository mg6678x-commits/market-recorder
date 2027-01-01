import csv, json, time
import bot as b, fast as f

def test_fill_takes_only_our_limit():
    assert f.fill([(.52, 100), (.50, 1), (.51, 1)], .51) == .51        # 50c + 51c reaches $1
    assert f.fill([(.52, 100), (.50, 1)], .51) is None and f.fill([], .9) is None
def test_stream_message_reaches_the_right_coin():
    x = f.Fast(); x.feeds["btc"].add([[1000, 0, 0, 0, "5"]]); x.hear(json.dumps({"data": {"k": {"t": 2000, "s": "BTCUSDT", "c": "7.5"}}}))
    assert x.feeds["btc"].p == [5., 7.5] and time.time() - x.heard < 1
def test_signal_is_followed_and_graded(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "HERE", str(tmp_path)); monkeypatch.setattr(b, "HERE", str(tmp_path)); monkeypatch.setattr(f, "DELAYS", (0, .05)); x = f.Fast(); end = int(time.time()) + 40; slug = x.slug("btc", end)
    x.strike[slug] = 1; x.feeds["btc"].chance = lambda *a: .97; books = [.62, .70]
    monkeypatch.setattr(f, "get", lambda u, **q: {"settlement": 1} if "settlement" in u else {"marketData": {"offers": [{"px": {"value": books.pop(0)}, "qty": "50"}]}})
    x.check({slug: (.60, .62)}, time.time(), end); x.check({slug: (.60, .62)}, time.time(), end)
    for t in x.tasks: t.join()
    s = x.state["open"]; assert len(s) == 1 and s[0]["price_0"] == .62 and s[0]["price_0.05"] is None
    s[0]["end"] = 1; monkeypatch.setattr(f, "COLS", ["time_utc", "won", "price_0", "after_0", "profit_0", "price_0.05", "after_0.05", "profit_0.05"]); x.settle(); x.save()
    r = list(csv.DictReader(open(tmp_path / "fast_bets.csv")))[0]; assert abs(float(r["profit_0"]) - (.38 - .0695 * .62 * .38) / .62) < 1e-3 and r["profit_0.05"] == ""
    j = json.load(open(tmp_path / "fast.json")); assert j["delays"]["0"]["bets"] == 1 and j["delays"]["0.05"]["bets"] == 0
def test_no_way_to_order():
    s = open(f.__file__).read(); assert ".post(" not in s and "SECRET" not in s and "PM_US" not in s
