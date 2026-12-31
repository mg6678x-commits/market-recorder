# Can waiting offers beat Kalshi?

Paying the asking price loses after fees in almost every market type. Traders who post an offer and wait mostly pay no fee.

1. `sample_trades.py`, `score_trades.py`: real Kalshi trades from random moments, scored for both sides.
2. `makers.py`, `report.py`: a realistic test. Offer 1c above the best bid on the side priced 60-97c for up to 3 hours,
   4 h or 24 h before the end. It only fills if someone really traded at our price or lower.

First pass, Dec 6 - 31 2026 (dates still being added):

| | Filled | ROI | 90% range | Paying the ask instead |
|---|---|---|---|---|
| Offer the day before | 2,679 | +1.0% | -0.8 to +2.8 | -2.8% |
| Offer 4 hours before | 18,417 | -2.6% | -3.5 to -1.8 | -2.6% |

"NO side, the day before" looked good on Dec 19-31 (+3.5%) but not on Dec 6-18 (-0.6%), so it is not a rule yet.
On 15-minute markets waiting does not help: the offers that fill are mostly the ones that lose.
Research only, no orders.
