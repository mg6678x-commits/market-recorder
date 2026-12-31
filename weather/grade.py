"""Grades every logged forecast against the official result and writes weather/SCOREBOARD.md."""
import glob, os
import numpy as np, pandas as pd

API_FEE = .0695  # what Polymarket US charges bots; the "fee" column is the higher app rate
HERE = os.path.dirname(os.path.abspath(__file__))


def grade():
    files = sorted(glob.glob("data/weather_log/*.csv"))
    if not files:
        return "No forecasts logged yet."
    L = pd.concat([pd.read_csv(f) for f in files])
    # a late run would compare our older forecast with newer prices, so only on-time logs count
    due = pd.to_datetime(L.date).astype("datetime64[s]").astype("int64")
    L = L[L.ts <= due + np.where(L.when == "eve", -2, 13) * 3600 + 4500]
    if L.empty:
        return "No on-time forecasts logged yet."
    H = pd.read_csv(f"{HERE}/history.csv").dropna(subset=["y"]).drop_duplicates(["st", "date", "kind"])
    H["date"] = H.date.astype(str).str[:10]
    Z = L.merge(H[["st", "date", "kind", "y"]], on=["st", "date", "kind"])
    head = f"# Weather forecast vs market\n\nLogged {L.event.nunique()} city-days, {Z.event.nunique()} finished. No bets are placed.\n"
    if Z.empty:
        return head + "\nResults come in about a day and a half after each forecast.\n"
    Z["won"] = ((Z.lo <= Z.y) & (Z.y <= Z.hi)).astype(int)
    Z["mid"] = (Z.bid.fillna(0) + Z.ask.fillna(1)) / 2
    Z["mk"] = Z.mid / Z.groupby(["when", "event"]).mid.transform("sum")
    c = np.where(Z.lo < -900, Z.hi - 1, np.where(Z.hi > 900, Z.lo + 1, (Z.lo + Z.hi) / 2))
    Z["mt"] = c * Z.mk
    rows = []
    for name, g in [("Evening before", Z[Z.when == "eve"]), ("Morning of", Z[Z.when == "morn"]), ("All", Z)]:
        if g.empty:
            continue
        e = g.groupby(["when", "event"]).agg(y=("y", "first"), ours=("ours", "first"), nbm=("nbm", "first"), mt=("mt", "sum"))
        bets = []
        for r in g.itertuples():
            f = API_FEE
            for p, px, won in ((r.our_chance, r.ask, r.won), (1 - r.our_chance, 1 - r.bid, 1 - r.won)):
                if px == px and .03 < px < .97 and p - px - f * px * (1 - px) >= .08:
                    bets.append((won - px - f * px * (1 - px)) / px)
        rows.append([name, len(e), f"{(e.y - e.ours).abs().mean():.2f}", f"{(e.y - e.mt).abs().mean():.2f}",
                     f"{(e.y - e.nbm).abs().mean():.2f}", f"{((g.our_chance - g.won) ** 2).mean():.4f}",
                     f"{((g.mk - g.won) ** 2).mean():.4f}", len(bets), f"{100 * np.mean(bets):+.0f}%" if bets else "-"])
    cols = ["When", "City-days", "Our miss (F)", "Market miss (F)", "Official miss (F)", "Our odds error", "Market odds error",
            "Paper bets at 8%+ edge", "Paper ROI"]
    t = "\n".join("| " + " | ".join(map(str, r)) + " |" for r in [cols, ["---"] * len(cols)] + rows)
    return head + "\n" + t + "\n\nLower is better for miss and odds error. A bet is only worth making once our odds error is below the market's.\n"


if __name__ == "__main__":
    s = grade()
    open(f"{HERE}/SCOREBOARD.md", "w").write(s)
    print(s)
