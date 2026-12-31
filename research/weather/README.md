# Weather accuracy tests, Dec 31 2026
Question: which data makes the next-day high/low forecast more accurate, and is it better than the market?
10 airports, 2025-01 to 2026-12. Trained only on earlier months, scored on May 1 - Dec 30 2026 (average miss, F):

| Data added | High, evening before | Low, evening before | High, morning of |
|---|---|---|---|
| A official NWS blend (NBM) alone | 1.89 | 1.94 | 1.76 |
| B + each airport's recent misses | 1.95 | 1.99 | 1.80 |
| C + second model (GFS), run changes | 1.83 | 1.58 | 1.72 |
| D + sun, cloud, wind, humidity, mixing height | 1.77 | 1.54 | 1.66 |
| E + weather balloons | 1.76 | 1.54 | 1.64 |
| F + live airport readings vs forecast | 1.70 | 1.51 | 1.57 |

Update, same day (unfinished Dec 31 report removed; final code in /weather):

| Data added | High, evening before | Low, evening before | High, morning of |
|---|---|---|---|
| official alone | 1.88 | 1.94 | 1.76 |
| NOAA data (row F) | 1.69 | 1.51 | 1.56 |
| + HRRR | 1.62 | 1.46 | 1.45 |
| + European model (ECMWF IFS) | 1.60 | 1.43 | 1.43 |
| + European AI model (AIFS) | 1.53 | 1.39 | 1.39 |

Nearby stations added nothing once HRRR was in. Against real prices (Dec 29-30, 46 forecasts): our miss 1.69 F,
market 1.46 F; paper bets at 5%+ edge -43%, 8%+ edge -54%. Not good enough to bet.

# Six weeks of real prices (Kalshi, Nov 16 - Dec 30 2026)
Kalshi's daily high/low markets settle on the same official reports for 9 of our 10 airports, and its price history is
public. 811 city-days, 1,217 forecasts (evening and morning), models trained only on earlier dates:

| | Avg miss (F) | Odds error |
|---|---|---|
| Official forecast | 2.00 | 0.1292 |
| Ours (all sources) | 1.45 | 0.1103 |
| Market | 1.11 | 0.0912 |

- Betting our model against the market at 8%+ edge: 1,783 paper bets, -22% (90% range -31 to -13).
- Best blend of our forecast with the market's price puts 0% weight on ours, in both halves. It adds nothing yet.
- Found by looking: evening favorites priced 60-92c returned +11.4% on 145 bets. Check on 28 random older days
  (May-Nov, never looked at): +2.7% on 57 bets, range -12 to +19. Unproven. Rest of the older prices still to pull.
Scripts: kal.py, kvs.py, kv2.py, kh.py, kh2.py, kfav.py
