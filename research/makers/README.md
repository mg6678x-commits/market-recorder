# Can waiting offers beat Kalshi?

Paying the asking price loses after fees in almost every market type. Traders who post an offer and wait mostly pay no fee.

1. `sample_trades.py`, `score_trades.py`: real Kalshi trades from random moments, scored for both sides.
2. `makers.py`, `report.py`: a realistic test. Offer 1c above the best bid on the side priced 60-97c for up to 3 hours,
   4 h or 24 h before the end. It only fills if someone really traded at our price or lower.

All dates (mostly Nov 17 - Dec 31 2026):

| | Filled | ROI | 90% range | Paying the ask instead |
|---|---|---|---|---|
| Offer the day before | 5,029 | +0.4% | -0.9 to +1.8 | -3.3% |
| ... only dates before Dec 19 (fresh) | 3,683 | 0.0% | -1.5 to +1.5 | -3.7% |
| Offer 4 hours before | 32,075 | -3.5% | -4.1 to -2.9 | -3.2% |

Not a rule: on the fresh dates day-before offers only break even.
On 15-minute markets waiting does not help: the offers that fill are mostly the ones that lose.
Research only, no orders.
