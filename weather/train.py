"""Score each data source on unseen months, then (--save) train the final models. Run from a machine that has raw/."""
import glob, json, os, sys, warnings
import lightgbm as lgb, numpy as np, pandas as pd
import features as X
warnings.filterwarnings("ignore")
P = dict(objective="regression_l2", learning_rate=.03, num_leaves=12, min_data_in_leaf=60, feature_fraction=.6,
         bagging_fraction=.7, bagging_freq=1, lambda_l2=5, verbose=-1)
SETS = {"official alone": None, "NOAA data": X.NOAA, "+ HRRR": X.NOAA + X.HRRR,
        "+ European": X.NOAA + X.HRRR + X.IFS, "+ European AI": X.NOAA + X.HRRR + X.IFS + X.AIFS}


def fit(tr, fs, seeds=3):
    return [lgb.train({**P, "seed": s}, lgb.Dataset(tr[fs], tr.res), 300) for s in range(seeds)]


def pred(ms, d, fs):
    return d.nbm + np.mean([m.predict(d[fs]) for m in ms], 0)


def table(raw):
    load = lambda pat: pd.concat([pd.read_pickle(f) for f in sorted(glob.glob(f"{raw}/{pat}"))])
    R = X.add_obs(X.base(raw), raw)
    R = X.finish(X.add_ec(X.add_hrrr(R, load("hrrr_20*_*.pkl")), load("ec_20*_*.pkl")))
    return R


def drop_unfinished(raw):
    """A day's official report is only final about 36 hours after the day starts."""
    for f in glob.glob(f"{raw}/cli_*.csv"):
        c = pd.read_csv(f)
        pulled = pd.Timestamp(os.path.getmtime(f), unit="s")
        c.loc[pd.to_datetime(c.date) + pd.Timedelta(hours=36) > pulled, ["high", "low"]] = np.nan
        c.to_csv(f, index=False)


if __name__ == "__main__":
    raw = sys.argv[1]
    drop_unfinished(raw)
    R = table(raw)
    R.to_pickle(f"{raw}/../table.pkl")
    R = R.dropna(subset=["res"])
    best = "+ European AI"
    for (w, k), G in R.groupby(["when", "kind"]):
        base = None
        for name, fs in SETS.items():
            E = []
            for m in pd.date_range("2026-05-01", "2026-12-01", freq="MS"):
                te = G[(G.date >= m) & (G.date < m + pd.offsets.MonthBegin(1))]
                E.append(te.assign(p=pred(fit(G[G.date < m - pd.Timedelta(days=2)], fs), te, fs) if fs else te.nbm))
            E = pd.concat(E)
            ab = (E.y - E.p).abs()
            day = ab.groupby(E.date).mean()
            base = day if base is None else base
            d = base - day
            print(f"{w} {k:5s} {name:16s} n {len(E)} avg miss {ab.mean():.3f} rmse {((E.y - E.p) ** 2).mean() ** .5:.3f} "
                  f"gain {d.mean():+.3f} t {d.mean() / (d.std() / len(d) ** .5) if d.std() else 0:.1f}", flush=True)
        if "--save" in sys.argv:  # E holds the best set's honest out-of-sample misses
            fs = SETS[best]
            E["ae"] = (E.y - E.p).abs()
            sd = lgb.train({**P, "num_leaves": 6, "min_data_in_leaf": 120}, lgb.Dataset(E[fs], E.ae), 80)
            z = (E.y - E.p) / (1.25 * np.clip(sd.predict(E[fs]), .7, None))
            for i, m in enumerate(fit(G, fs)):
                m.save_model(f"models/{w}_{k}_{i}.txt")
            sd.save_model(f"models/{w}_{k}_sd.txt")
            json.dump(dict(features=fs, scale=max(1.0, float(z.std())), trained_to=str(G.date.max().date()),
                           test_miss=round(E.ae.mean(), 3)), open(f"models/{w}_{k}.json", "w"))
    if "--save" in sys.argv:
        h = R[R.date >= R.date.max() - pd.Timedelta(days=90)][["st", "when", "kind", "date", "nbm", "y", "res"]]
        h.to_csv("history.csv", index=False)
