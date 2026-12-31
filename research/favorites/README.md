# Pre-match favourites rule, checked on Kalshi

The live tennis rule buys ITF singles favourites at 75-90c shortly before the start and skips M15/W15.
Kalshi lists the same matches, so its price history can test the rule on far more matches than the bot has bet.

**Kalshi, Nov 17 - Dec 31 2026**, price 4 h before the match ended, after a 0.0695 fee:

| | Bets | Won | ROI | 90% range |
|---|---|---|---|---|
| The rule | 592 | 86.1% | +3.4% | +0.7 to +6.2 |
| Before Dec 19 only (rule not chosen yet) | 527 | 85.6% | +2.8% | -0.4 to +5.7 |
| M15 (skipped by the bot) | 501 | | -2.4% | |
| W15 (skipped by the bot) | 392 | | -1.4% | |

**Older matches do not confirm it.** Jun 29 - Nov 25 2026 (`HISTORY.md`, still being extended back to May): 3,067 bets, 82.6% won,
**-0.9%** (90% range -2.2 to +0.6). August and October lost, November won. The good result above is most likely a good stretch.

Limits: these are Kalshi prices, not Polymarket US prices, and "4 h before the end" stands in for "just before the start".
Waiting at the bid instead of paying the ask filled 46 of 530 times and those bets returned -2.1%, so it does not help.

`history.py` repeats the test on Kalshi's older archive (May - Nov 2026) and writes `HISTORY.md`. Research only, no orders.
