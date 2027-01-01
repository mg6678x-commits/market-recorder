# Model tournament on Kalshi data (Dec 31 2026)

14 models and about 20 hand-made rules, 17,880 settings, 6 arenas, Nov 17 - Dec 31 2026. Learned on the first half of the days,
picked on the next fifth, scored on the last 30%. Full fees.

Clues beyond the market price: real coin prices, realised and options-implied volatility, volume, buyer/seller flow, funding, fear & greed,
gold and euro moves, time of day and news times; team strength, rest, back-to-backs, form, scoring pace, opening sportsbook lines;
tennis fatigue, form, level, round, head-to-head, betting volume.

| Arena | 30 best settings when picked | Same settings on new dates |
|---|---|---|
| Tennis | +7.1% | +0.2% |
| US sports | +6.9% | -4.6% |
| Every other market type | +3.1% | -5.3% |
| Metals, energy, currencies, bonds (15 min) | +4.2% | -2.6% |
| Coins (15 min) | +5.4% | -0.3% |
| Hourly markets | +12.4% | +5.3%, but see below |

**Hourly was a data flaw.** The list only held markets that traded at some point, and long shots often get their first trade because the
price moved their way. Bets on not-yet-traded markets showed +22%, already-traded ones -3.2%. With that closed and only past data used
for learning, nothing was left (`cross.py`, `cross2.py`, `cross3.py`).

**Contradicting prices.** Inside Kalshi: 13 tiny cases in 528,776 checks (`arb.py`). Between Kalshi and Polymarket US: 1,995 in 9.6 hours,
nearly all gone within one 2-second look (`cross_site.py`).

**The best lead: Polymarket US follows Kalshi late in live games** (`speed.py`). Buy the cheap side on Polymarket US when Kalshi moves first.
1,615 offers still had 1+ share at a second request: +3.2c a share after fees by Kalshi's price 5 minutes later.
Games with a known result, held to the end: +4.8c (90% range +2.5 to +7.4, 1,116 buys). Both halves of the night positive.
One night only. Not known yet: whether a real order arrives in time. `lag/` now rechecks each one for 2.5 seconds.

Research only, no orders.
