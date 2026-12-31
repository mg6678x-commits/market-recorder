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

Against real Polymarket US prices (Dec 29-30 only, 46 events): the market was clearly more accurate and every
edge size lost about half its stake. More accurate than the official forecast is not yet enough.
Not tried yet: HRRR (hourly high-resolution model), nearby stations, ocean buoys, satellite cloud.
Order: pull.py (needs GFS and NBS), obs.py, model.py, addobs.py, fit.py, mkt.py.
