"""Reads data/lag and writes lag/LAG.md: how long Polymarket US takes to follow a Kalshi jump, and whether the cheap
price could have been bought in time."""
import glob, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FEE, JUMP, STEPS = .0695, .04, [1, 2, 5, 10, 20, 30, 45, 60, 120, 300]


def load(kind, folder="data/lag"):
    f = sorted(glob.glob(f"{folder}/{kind}/*.csv.gz"))
    return pd.concat([pd.read_csv(x) for x in f], ignore_index=True) if f else pd.DataFrame()


def at(t, v, x):
    """Value in force at time x (quotes are only saved when they change)."""
    i = np.searchsorted(t, x, "right") - 1
    return np.where(i >= 0, v[np.maximum(i, 0)], np.nan)


def jumps(k):
    """Moments when Kalshi's middle price moves 4c+ within 10 s, with a normal spread before and after."""
    t, m = k.ts.values, ((k.bid + k.ask) / 2).where(k.ask - k.bid <= .06).values
    out, last = [], -1e9
    for i in range(1, len(t)):
        old = float(at(t, m, t[i] - 10))
        if m[i] == m[i] and old == old and abs(m[i] - old) >= JUMP and t[i] - last > 120:
            out.append((t[i], old, m[i]))
            last = t[i]
    return out


def analyse(folder="data/lag"):
    Q, P = load("quotes", folder), load("pairs", folder)
    if Q.empty or P.empty:
        return None
    grp = P.drop_duplicates("market").set_index("market").group
    rows = []
    for mk, g in Q.sort_values("ts").groupby("market"):
        u, k = g[g.site == "U"], g[g.site == "K"]
        if len(u) < 2 or len(k) < 2:
            continue
        ut, ub, ua, kt = u.ts.values, u.bid.values, u.ask.values, k.ts.values
        km = ((k.bid + k.ask) / 2).values
        for T, old, new in jumps(k):
            b0, a0 = float(at(ut, ub, T - 10)), float(at(ut, ua, T - 10))
            if not (a0 - b0 <= .12) or T + 300 > max(ut[-1], kt[-1]):
                continue
            d, x = np.sign(new - old), dict(market=mk, group=grp.get(mk, "?"), T=T, size=abs(new - old))
            for s in STEPS:
                b, a = float(at(ut, ub, T + s)), float(at(ut, ua, T + s))
                x[f"mv{s}"] = d * ((b + a) / 2 - (b0 + a0) / 2)
                px = a if d > 0 else 1 - b
                edge = (new if d > 0 else 1 - new) - px - FEE * px * (1 - px)
                x[f"ok{s}"] = edge >= .01 and .02 < px < .98
                later = float(at(kt, km, T + 300))
                x[f"pl{s}"] = 100 * ((later if d > 0 else 1 - later) - px - FEE * px * (1 - px))
            rows.append(x)
    return pd.DataFrame(rows)


def report(folder="data/lag"):
    J, O = analyse(folder), load("offers", folder)
    out = ["# How fast does Polymarket US follow Kalshi?\n\nRecord only, no bets. A jump = Kalshi's middle price moves 4c+ within 10 seconds.\n"]
    if J is None or J.empty:
        return out[0] + "\nNo jumps recorded yet.\n"
    J["type"] = np.where(J.group == "weather", "Weather", np.where(J.group.isin(["atp", "wta", "itfme", "itfwo"]), "Tennis", "Other live games"))
    for name in ("Weather", "Tennis", "Other live games"):
        g = J[J.type == name]
        if g.empty:
            continue
        out.append(f"\n## {name}: {len(g)} jumps in {g.market.nunique()} markets\n\n| Seconds after | Polymarket US has moved | Still 1c+ cheap after fees | Avg result if bought then (c per share, vs Kalshi 5 min later) |\n|---|---|---|---|")
        for s in STEPS:
            ok = g[g[f"ok{s}"]]
            out.append(f"| {s} | {100 * g[f'mv{s}'].sum() / g['size'].sum():.0f}% | {100 * len(ok) / len(g):.0f}% | {ok[f'pl{s}'].mean():+.1f} ({len(ok)}) |" if len(ok) else
                       f"| {s} | {100 * g[f'mv{s}'].sum() / g['size'].sum():.0f}% | 0% | - |")
    if len(O):
        O = O[(O.qty > 0) & (O.price > 0)]
        out.append(f"\nCheap offers checked in the real order book: {len(O)}, middle size {O.qty.median():.0f} shares.\n")
    out.append(speed(folder))
    return "\n".join(out) + "\n"


def speed(folder):
    """Would a real order have got there in time? Each cheap price is looked at again within about 2.5 seconds."""
    W, Q = load("speed", folder), load("quotes", folder)
    if W.empty:
        return ""
    K = {m: (g.ts.values, ((g.bid + g.ask) / 2).values) for m, g in Q[Q.site == "K"].sort_values("ts").groupby("market")}
    v = np.array([float(at(*K[m], t + 300)) if m in K else np.nan for m, t in zip(W.market, W.ts)])
    W["gain"] = 100 * (np.where(W.side == "YES", v, 1 - v) - W.seen - FEE * W.seen * (1 - W.seen))
    W["q"] = W.qty.clip(upper=20)
    gone = W[W.qty < 1].groupby("id").step.min()
    n = W.id.nunique()
    out = [f"\n## Would an order get there in time? {n} cheap prices\n\nProfit = up to 20 shares each, after the fee, judged by Kalshi's price 5 minutes later.\n",
           "| Seconds after we saw it | Still there (1+ share) | Middle size | Cents a share | Profit if all bought |", "|---|---|---|---|---|"]
    for k, g in W.groupby("step"):
        h = g[(g.qty >= 1) & g.gain.notna()]
        known = max(1, len(g) + int((gone < k).sum()))  # a check that got no answer isn't counted either way
        out.append(f"| {g.after.median():.1f} | {100 * (g.qty >= 1).sum() / known:.0f}% | {h.qty.median() if len(h) else 0:.0f} | "
                   f"{(h.gain * h.q).sum() / max(1e-9, h.q.sum()):+.1f} | ${(h.gain * h.q).sum() / 100:+.2f} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    s = report()
    open(f"{HERE}/LAG.md", "w").write(s)
    print(s)
