"""Teaches the tennis model from our own finished matches only (the tennis bot's results file), no outside data.
Two things are learned for four groups (men / women, UTR / everything else): how often servers win points, and how much a player's
level on the day can differ from what the market thought before the match.
  python form/own.py            learn from every match so far and save own.json (only run on purpose: it changes the paper bets)"""
import csv, io, json, os, re, sys
from datetime import datetime, timezone
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from model import Model
BASE, SPREAD = (.47, .50, .53, .56, .59, .62, .65), (.055, .075, .095, .11, .125, .14, .16, .18, .20)
group = lambda tour, slug: f"{tour} {'utr' if slug.startswith('utr') else 'other'}"


def sets(s):
    z = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", s or "")]
    done = lambda a, b: max(a, b) == 7 and min(a, b) in (5, 6) or max(a, b) == 6 and min(a, b) <= 4
    return z if len(z) in (2, 3) and all(done(*x) for x in z) else None


def matches(rows):
    """Finished matches with a pre-match price and a clean score, once each."""
    out = {}
    for r in rows:
        z = sets(r.get("final_score"))
        if z and r.get("prior_home") and r.get("winner") in ("home", "away") and r.get("tour") in ("men", "women"):
            out.setdefault(r["slug"], dict(group=group(r["tour"], r["slug"]), day=r["time_utc"][:10], p=min(max(float(r["prior_home"]), .03), .97), z=z, won=int(r["winner"] == "home")))
    return list(out.values())


def fit(M, memo={}):
    """The setting that makes the scores we really saw most likely, for each group."""
    out = {}
    for g in sorted({m["group"] for m in M}):
        D, best = [m for m in M if m["group"] == g], None
        for k in [(b, s) for b in BASE for s in SPREAD]:
            if k not in memo:
                memo[k] = Model(*k)
            x, v = memo[k], 0
            for m in D:
                w = x.prior(m["p"]).copy()
                for s in m["z"]:
                    w = w * x.like(*s)
                v += np.log(w.sum())
            if best is None or v > best[0]:
                best = (v, k)
        out[g] = dict(base=best[1][0], spread=best[1][1], matches=len(D))
    return out


if __name__ == "__main__":
    import paper
    rows = list(csv.DictReader(io.StringIO(paper.get(paper.RAW.replace("snapshots_{}", "results")).text)))
    M = matches(rows)
    d = dict(learned_utc=datetime.now(timezone.utc).isoformat(timespec="minutes"), first=min(m["day"] for m in M), last=max(m["day"] for m in M), groups=fit(M))
    with open(f"{HERE}/own.json", "w") as f:
        json.dump(d, f, indent=1)
    print(json.dumps(d, indent=1))
