# market-recorder
Records prices and results for every open Polymarket US market. Record only: no orders, no keys.
See the top of `recorder.py` for the files it writes. Goal: find market types that are priced wrong often
enough to beat the fees, then check them on newer data before any paper or real betting.

- `recorder.py`: all-market price recorder
- `weather/`: daily temperature forecast logged against the market, graded in `weather/SCOREBOARD.md`
