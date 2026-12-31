"""Reads the rows from updown.py and scores the rule. python report.py 15M|H [folder]"""
import pickle, re, sys
import numpy as np, pandas as pd
FEE = lambda p: .0695 * p * (1 - p)
CRYPTO = "BTC ETH SOL XRP DOGE BNB HYPE ZEC TON NEAR BCH ADA".split()
COLS = ["type", "event", "ticker", "end", "strike", "left", "yes", "ask", "bid", "won", "sell", "low", "vol"]


def load(kind, folder):
    D = pd.DataFrame(pickle.load(open(f"{folder}/rows_{kind}.pkl", "rb"))[1], columns=COLS)
    D = D[(D.ask - D.bid) <= .05].copy()
    D["hold"] = (D.won - D.ask - FEE(D.ask)) / D.ask
    out = (D.sell - .01).clip(lower=.01)                     # sold a cent under the stop
    D["stop"] = np.where(D.sell.notna(), (out - FEE(out) - D.ask - FEE(D.ask)) / D.ask, D.hold)
    D["day"] = pd.to_datetime(D.end, unit="s").dt.tz_localize("UTC").dt.tz_convert("America/New_York").dt.date
    D["coin"] = D.type.str.extract("KX(" + "|".join(CRYPTO) + ")(?:15M|D|H|E|MAXH|MINH)?$")[0].fillna(D.type)
    return D.sort_values("end")


def score(g, col="stop", n=1000):
    if len(g) < 5:
        return None
    a = g.groupby("day")[col].agg(["sum", "count"]).values
    i = np.random.default_rng(1).integers(0, len(a), (n, len(a)))
    b = a[i, 0].sum(1) / a[i, 1].sum(1)
    return dict(bets=len(g), price=round(g.ask.mean(), 3), won=round(100 * g.won.mean(), 1), stopped=round(100 * g.sell.notna().mean(), 1),
                roi=round(100 * g[col].mean(), 1), lo=round(100 * np.quantile(b, .05), 1), hi=round(100 * np.quantile(b, .95), 1),
                hold=round(100 * g.hold.mean(), 1))


def halves(g, col="stop"):
    days = sorted(g.day.unique())
    m = days[len(days) // 2] if days else None
    return [round(100 * x[col].mean(), 1) if len(x) else None for x in (g[g.day < m], g[g.day >= m])]


def table(groups):
    R = []
    for k, g in groups:
        s = score(g)
        if s:
            R.append({"": k, **s, "half1": halves(g)[0], "half2": halves(g)[1]})
    return pd.DataFrame(R)


if __name__ == "__main__":
    kind, folder = sys.argv[1], sys.argv[2]
    D = load(kind, folder)
    pd.set_option("display.width", 200, "display.max_rows", 400, "display.max_columns", 30)
    print(len(D), "rows", D.ticker.nunique(), "markets", D.day.min(), D.day.max())
    A = D[D.ask.between(.85, .9499)]
    print("\nLIVE RULE, 4 min left, by type\n", table([("all", A[A.left == 4])] + list(A[A.left == 4].groupby("type"))).to_string(index=False))
    B = D[D.type.str.contains("BTC15M")]
    print("\nBTC 15M, live price range, by minutes left\n", table(B[B.ask.between(.85, .9499)].groupby("left")).to_string(index=False))
    print("\nall types, live price range, by minutes left\n", table(A.groupby("left")).to_string(index=False))
    bands = pd.cut(D.ask, [.6, .7, .75, .8, .85, .9, .95, .985], right=False).astype(str)
    print("\nall types, by price band (4 min left)\n", table(D[D.left == 4].groupby(bands)).to_string(index=False))
