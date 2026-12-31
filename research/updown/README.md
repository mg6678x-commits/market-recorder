# The live BTC rule on Kalshi's 15-minute markets

Rule: with 4 minutes left, buy the side priced 85-95c. Sell if it drops to 30c, else hold.
Kalshi Nov 16 - Dec 31 2026, one-minute prices, bought at the ask, after a 0.0695 fee, stop sold 1c under 30c.

| Markets | Bets | Won | ROI | 90% range |
|---|---|---|---|---|
| All 29 types | 20,459 | 90.0% | -1.0% | -1.4 to -0.6 |
| BTC only | 1,028 | 91.0% | -0.5% | -1.9 to +0.9 |
| 9 coins | 8,776 | 90.2% | -1.0% | -1.7 to -0.3 |
| Coin race | 1,793 | 89.8% | -0.9% | -2.0 to +0.1 |
| Metals and energy | 5,370 | 90.0% | -0.9% | -1.6 to -0.2 |
| Currencies | 3,295 | 89.1% | -1.5% | -2.4 to -0.5 |
| Bond yields | 1,053 | 90.8% | -0.1% | -1.9 to +1.7 |
| S&P 500 | 172 | 89.5% | -0.5% | -3.8 to +2.7 |

Holding without the stop gives the same -1.0%. Every entry minute from 1 to 14 loses after fees on all types together.
With 12 minutes left (the same share of the window as 4 of 5 minutes): -2.1% on 10,915 bets.

Limits: Kalshi has no 5-minute market, so this tests the idea, not the exact market the bot trades. The bot also checks
that BTC is on the right side of its target and skips calm markets; that could not be copied exactly.
Hourly markets are collected by the same workflow (`updown.yml`). Research only, no orders.
