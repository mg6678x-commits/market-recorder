"""Builds one row per airport / day / forecast time. Used unchanged for training and for the live forecast."""
import glob, os, warnings
from datetime import timedelta
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
ST = ["KNYC", "KMIA", "KMDW", "KLAX", "KSFO", "KPHL", "KAUS", "KSEA", "KATL", "KDSM"]


def decision(date, when):
    return date - timedelta(hours=2) if when == "eve" else date + timedelta(hours=13)


def raob(raw, s):
    try:
        d = pd.read_csv(f"{raw}/raob_{s}.csv.gz", low_memory=False, na_values=["M"])
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return None
    d["t"] = pd.to_datetime(d["validUTC"], format="ISO8601")
    p, T, W, o = "pressure_mb", "tmpc", "dwpc", {}
    for t, g in d.groupby("t"):
        g = g.dropna(subset=[p, T]).sort_values(p)
        if len(g) < 8:
            continue
        f = lambda c, x: np.interp(x, g[p].values.astype(float), g[c].astype(float).ffill().bfill().values)
        o[t] = dict(t925=f(T, 925), t850=f(T, 850), t700=f(T, 700), t500=f(T, 500), d850=f(T, 850) - f(W, 850),
                    d700=f(T, 700) - f(W, 700), d500=f(T, 500) - f(W, 500), inv=f(T, 925) - float(g[T].iloc[-1]))
    return pd.DataFrame(o).T.sort_index()


def base(raw, stations=ST):
    R = []
    for s in stations:
        c = pd.read_csv(f"{raw}/cli_{s}.csv", na_values=["M"])
        c["date"] = pd.to_datetime(c.date)
        c = c.set_index("date")[["high", "low"]].apply(pd.to_numeric, errors="coerce")
        N, G = (pd.read_csv(f"{raw}/{m}_{s}.csv.gz", low_memory=False).drop_duplicates(["runtime", "ftime"])
                for m in ("NBS", "GFS"))
        for d in (N, G):
            for k in ("runtime", "ftime"):
                d[k] = pd.to_datetime(d[k], format="ISO8601")
        for k in ("tmp", "dpt", "wsp", "wdr", "sky", "gst", "sol", "mht", "tws", "twd", "txn", "xnd", "p12", "tsd",
                  "ssd", "psn", "pra"):
            N[k] = pd.to_numeric(N[k], errors="coerce")
        N["u"], N["v"] = N.wsp * np.sin(np.radians(N.wdr)), N.wsp * np.cos(np.radians(N.wdr))
        N["tu"], N["tv"] = N.tws * np.sin(np.radians(N.twd)), N.tws * np.cos(np.radians(N.twd))
        Ng, Gg = dict(list(N.groupby("runtime"))), dict(list(G.groupby("runtime")))
        nr, gr, ra = np.array(sorted(Ng)), np.array(sorted(Gg)), raob(raw, s)
        for D in c.index:
            for when in ("eve", "morn"):
                dec = decision(D, when)
                i = np.searchsorted(nr, np.datetime64(dec - timedelta(minutes=80)), "right") - 1
                j = np.searchsorted(gr, np.datetime64(dec - timedelta(hours=4, minutes=30)), "right") - 1
                if i < 1 or j < 0 or dec - pd.Timestamp(nr[i]) > timedelta(hours=14):
                    continue
                n, n0 = (Ng[pd.Timestamp(nr[x])].set_index("ftime") for x in (i, i - 1))
                g = Gg[pd.Timestamp(gr[j])].set_index("ftime")
                for kind, ft in (("high", D + timedelta(hours=24)), ("low", D + timedelta(hours=12))):
                    if ft not in n.index or n.txn.get(ft) != n.txn.get(ft):
                        continue
                    a, b = (12, 24) if kind == "high" else (0, 15)
                    w = n.loc[D + timedelta(hours=a):D + timedelta(hours=b)]
                    late = n.loc[D + timedelta(hours=24):D + timedelta(hours=32)].tmp
                    x = dict(st=s, date=D, when=when, kind=kind, y=c[kind][D], nbm=n.txn[ft], xnd=n.xnd[ft],
                             gfs=pd.to_numeric(g.n_x, errors="coerce").get(ft, np.nan), prev=n0.txn.get(ft, np.nan),
                             late=late.min() if kind == "low" else late.max(),
                             early=n.loc[D + timedelta(hours=5):D + timedelta(hours=9)].tmp.max())
                    if len(w):
                        x.update({k: w[k].mean() for k in ("dpt", "wsp", "u", "v", "tu", "tv", "sky", "mht", "p12",
                                                           "gst", "ssd", "tsd")},
                                 sol=w.sol.max(), tmx=w.tmp.max(), tmn=w.tmp.min(), snow=w.psn.max())
                    if ra is not None and len(ra):
                        z = ra[ra.index <= (dec - timedelta(minutes=100)).to_datetime64()]
                        if len(z) and dec - z.index[-1] < timedelta(hours=26):
                            x.update(z.iloc[-1].to_dict())
                    x["doy"] = D.dayofyear
                    R.append(x)
    return pd.DataFrame(R)


def add_obs(R, raw):
    out = []
    for s, G in R.groupby("st"):
        o = pd.read_csv(f"{raw}/obs_{s[1:]}.csv.gz", low_memory=False)
        o["t"] = pd.to_datetime(o.valid)
        for c in ("tmpf", "dwpf", "sknt", "alti"):
            o[c] = pd.to_numeric(o[c], errors="coerce")
        o = o.dropna(subset=["tmpf"]).drop_duplicates("t").set_index("t").sort_index()
        N = pd.read_csv(f"{raw}/NBS_{s}.csv.gz", usecols=["runtime", "ftime", "tmp", "dpt"], low_memory=False)
        for k in ("runtime", "ftime"):
            N[k] = pd.to_datetime(N[k], format="ISO8601")
        N = N.drop_duplicates(["runtime", "ftime"])
        N["lead"] = (N.ftime - N.runtime).dt.total_seconds() / 3600
        f = N[(N.lead >= 6) & (N.lead <= 12)].sort_values("lead", kind="stable").drop_duplicates("ftime")
        f = f.set_index("ftime").sort_index()
        near = lambda c: o[c].reindex(f.index, method="nearest", tolerance=pd.Timedelta(minutes=40))
        e = near("tmpf") - pd.to_numeric(f.tmp, errors="coerce")
        ed = near("dwpf") - pd.to_numeric(f.dpt, errors="coerce")
        rows, h = [], lambda n: pd.Timedelta(hours=n)
        for r in G.itertuples():
            dec, x = decision(r.date, r.when) - pd.Timedelta(minutes=10), {}
            z = o.loc[dec - h(26):dec]
            if len(z) > 5:
                l, a, b = z.iloc[-1], e.loc[dec - h(14):dec], ed.loc[dec - h(14):dec]
                p6, d1 = z.alti.loc[:dec - h(6)], z.loc[:dec - h(23)]
                x = dict(e_last=a.iloc[-1] if len(a) else np.nan, e_mean=a.mean(),
                         ed_last=b.iloc[-1] if len(b) else np.nan, ed_mean=b.mean(), o_t=l.tmpf, o_d=l.dwpf,
                         o_w=l.sknt, o_dp=l.alti - (p6.iloc[-1] if len(p6) else np.nan),
                         o_ch=l.tmpf - (d1.tmpf.iloc[-1] if len(d1) else np.nan),
                         o_max=z.tmpf.loc[dec - h(12):].max(), o_min=z.tmpf.loc[dec - h(12):].min())
            rows.append(x)
        out.append(pd.concat([G.reset_index(drop=True), pd.DataFrame(rows)], axis=1))
    return pd.concat(out).reset_index(drop=True)


def wide(H, vals, pre):
    W = H.pivot_table(index=["st", "date", "when"], columns="h", values=vals)
    W.columns = [f"{pre}{a}_{b}" for a, b in W.columns]
    return W.reset_index()


def col(W, name):
    return W[name] if name in W else pd.Series(np.nan, index=W.index)


def add_hrrr(R, H):
    W = wide(H.drop_duplicates(["date", "when", "h", "st"]), ["t", "tx"], "hr_")
    for h in (9, 12, 14, 18, 20, 22, 24, 29):
        for k in ("t", "tx"):
            W[f"hr_{k}_{h}"] = col(W, f"hr_{k}_{h}")
    hi = W[[f"hr_t_{h}" for h in (18, 20, 22, 24)]]
    W["hr_max"] = hi.max(axis=1).where(hi.notna().sum(axis=1) >= 3)
    W["hr_mx"] = W[[f"hr_tx_{h}" for h in (18, 20, 22, 24)]].max(axis=1)
    W["hr_min"] = W[["hr_t_9", "hr_t_12", "hr_t_14"]].min(axis=1)
    return R.merge(W, on=["st", "date", "when"], how="left")


EC_H = {"ifs": (9, 12, 15, 18, 21, 24, 30), "aifs": (12, 18, 24, 30)}


def add_ec(R, E):
    """European model (ifs) and its AI version (aifs), in F."""
    E = E.drop_duplicates(["date", "when", "model", "h", "st"]).copy()
    for c in ("2t", "2t_m", "mx2t3", "mn2t3"):
        E[c] = col(E, c) * 1.8 - 459.67
    for m, hs in EC_H.items():
        e = E[E.model == m]
        out = [f"{m}_{k}_{h}" for k in ("2t", "2t_m") for h in hs]
        if e.empty:
            for c in out + [m + "_max", m + "_min"]:
                R[c] = np.nan
            continue
        w = wide(e, ["2t", "2t_m"], m + "_")
        for c in out:
            w[c] = col(w, c)
        w[m + "_max"] = w[[f"{m}_2t_{h}" for h in hs if h in (18, 21, 24)]].max(axis=1)
        w[m + "_min"] = w[[f"{m}_2t_{h}" for h in hs if h in (9, 12, 15)]].min(axis=1)
        R = R.merge(w, on=["st", "date", "when"], how="left")
    return R


def finish(R, history=None):
    """Turn everything into differences from the official forecast, and add each airport's recent misses.
    history: older rows (st, when, kind, date, res) used for the recent misses in live mode."""
    R = R.copy()
    for c in [c for c in R if c not in ("st", "date", "when", "kind")]:
        R[c] = pd.to_numeric(R[c], errors="coerce")
    R = R.dropna(subset=["nbm"])
    R["res"] = R.y - R.nbm
    R.loc[R.res.abs() >= 30, "res"] = np.nan
    H = R[["st", "when", "kind", "date", "res"]]
    if history is not None:
        H = pd.concat([history[H.columns], H])
    H = H.sort_values("date", kind="stable").drop_duplicates(["st", "when", "kind", "date"], keep="last")
    out = []
    for (st, when, kind), g in H.groupby(["st", "when", "kind"]):
        s = g.set_index("date").res.asfreq("D").shift(2)  # only results that were final by then
        out.append(pd.DataFrame(dict(st=st, when=when, kind=kind, date=s.index,
                                     b5=s.rolling(5, min_periods=2).mean().values,
                                     b20=s.rolling(20, min_periods=8).mean().values,
                                     b60=s.rolling(60, min_periods=20).mean().values)))
    R = R.merge(pd.concat(out), on=["st", "when", "kind", "date"], how="left")
    n = R.nbm
    R["gd"], R["pd_"], R["ld"], R["ed"] = R.gfs - n, n - R.prev, R.late - n, R.early - n
    R["tm"], R["tn"], R["dd"] = R.tmx - n, R.tmn - n, R.dpt - n
    R["t850a"], R["t925a"] = R.t850 * 1.8 + 32 - n, R.t925 * 1.8 + 32 - n
    for c in [c for c in R if c.startswith(("hr_", "ifs_", "aifs_"))] + ["o_t", "o_d", "o_max", "o_min"]:
        R[c] = R[c] - n
    R["sc"] = R.st.map({s: i for i, s in enumerate(sorted(ST))})
    R["s1"], R["c1"] = np.sin(R.doy / 58.1), np.cos(R.doy / 58.1)
    return R.sort_values("date", kind="stable").reset_index(drop=True)


NOAA = ["sc", "b5", "b20", "b60", "s1", "c1", "xnd", "gd", "pd_", "ld", "ed", "tm", "tn", "dd", "wsp", "u", "v", "tu",
        "tv", "sky", "mht", "p12", "gst", "ssd", "tsd", "sol", "snow", "t850a", "t925a", "t700", "t500", "d850",
        "d700", "d500", "inv", "e_last", "e_mean", "ed_last", "ed_mean", "o_t", "o_d", "o_w", "o_dp", "o_ch",
        "o_max", "o_min"]
HRRR = [f"hr_{k}_{h}" for k in ("t", "tx") for h in (9, 12, 14, 18, 20, 22, 24, 29)] + ["hr_max", "hr_mx", "hr_min"]
IFS = [f"ifs_{k}_{h}" for k in ("2t", "2t_m") for h in EC_H["ifs"]] + ["ifs_max", "ifs_min"]
AIFS = [f"aifs_{k}_{h}" for k in ("2t", "2t_m") for h in EC_H["aifs"]] + ["aifs_max", "aifs_min"]
