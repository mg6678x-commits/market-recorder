"""Reads quotes.csv.gz and writes RESULTS.md. A pattern only counts if it was found in the first half and repeats in the second."""
import json, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FEE = .0695  # Polymarket US bot rate; Kalshi's is about the same
A = json.load(open(f"{HERE}/active.json"))
Q = pd.read_csv(f"{HERE}/quotes.csv.gz")
early = Q[Q.bid == "early"].groupby("series").size() / Q.groupby("series").size()
Q = Q[(Q.bid != "early") & ~Q.series.isin(early[early > .03].index)].copy()  # types whose markets close early on the answer would cheat
Q["bid"], Q["ask"] = pd.to_numeric(Q.bid), pd.to_numeric(Q.ask)
Q = Q[(Q.ask - Q.bid <= .06) & (Q.bid > 0) & (Q.ask < 1)]
Q["cat"] = Q.series.map(lambda s: (A.get(s) or [0, 0, "?"])[2])
Y = Q.assign(side="YES", px=Q.ask, w=Q.won)
N = Q.assign(side="NO", px=1 - Q.bid, w=1 - Q.won)
B = pd.concat([Y, N])
B = B[B.px.between(.03, .97)]
B["r"] = (B.w - B.px - FEE * B.px * (1 - B.px)) / B.px
B["band"] = pd.cut(B.px, [0, .15, .35, .5, .65, .8, .9, .97], labels=["3-15c", "15-35c", "35-50c", "50-65c", "65-80c", "80-90c", "90-97c"])
B["half"] = np.where(B.snap < B.snap.median(), 1, 2)


def stat(g):
    e = g.groupby("event").r.agg(["sum", "size"])
    n = e["size"].sum()
    m = e["sum"].sum() / n
    se = np.sqrt(((e["sum"] - m * e["size"]) ** 2).sum()) / n  # by event: markets in one game move together
    return pd.Series(dict(n=n, events=len(e), roi=100 * m, se=100 * se, t=m / se if se else 0))


out = [f"# Kalshi scan\n\n{len(Q):,} quotes, {Q.series.nunique()} market types, {pd.to_datetime(Q.snap.min(), unit='s').date()} to {pd.to_datetime(Q.snap.max(), unit='s').date()}. ROI after fees, buying at the asking price.\n"]
tb = lambda d: d.round(1).to_markdown()
for name, key in (("By category and price", ["hours", "cat", "band"]),):
    g = B.groupby(key, observed=True).apply(stat)
    out.append(f"\n## {name}\n\n" + tb(g[g.n >= 200].reset_index()))
key = ["hours", "series", "side", "band"]
G = B.groupby(["half"] + key, observed=True).apply(stat).reset_index()
a, b = G[(G.half == 1) & (G.n >= 30) & (G.events >= 12)], G[G.half == 2]
J = a.merge(b, on=key, suffixes=("_1", "_2"))
J = J[J.n_2 >= 15]
f = J[J.t_1 > 2]
pool = lambda x: (x.roi_2 * x.n_2).sum() / x.n_2.sum() if len(x) else float("nan")
out.append(f"\n## Did patterns repeat?\n\nCells tested: {len(J)}. Looked good in the first half (t > 2): {len(f)} (luck alone gives about {len(J) * .023:.0f}). Their second-half ROI: {pool(f):+.1f}%. All cells: {pool(J):+.1f}%.\n")
top = J[(J.t_1 > 1.5) & (J.t_2 > 1.5)].assign(t=lambda x: (x.t_1 + x.t_2) / 2 ** .5).sort_values("t", ascending=False)
out.append("\n## Good in both halves (leads only)\n\n" + tb(top.head(40)[key + ["n_1", "roi_1", "t_1", "n_2", "roi_2", "t_2", "t"]]))
open(f"{HERE}/RESULTS.md", "w").write("\n".join(out))
print("\n".join(out)[:6000])
