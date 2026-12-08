SPY 15m Edge: live trend calls for SPY
======================================

What it is
----------
A live SPY dashboard (same idea as BTC 15m Edge). Every 15 minutes of the
trading day (9:30am-4:00pm ET) it calls whether SPY will finish that window
UP or DOWN, with honest odds, an opening call, a confident call (80%+) and
win-loss records.

Early call: locks 3 minutes into each window, and only when the odds are
60%+ (otherwise it says Skip). Tested at about 75% right on unseen days.

Confident calls: only in the first 6 minutes, once the odds have held above
the bar for 20 seconds. The bar is auto-picked on every retrain as the
lowest one that was at least 85% right on recent unseen days (85% right
now: 91% right on 67 calls over 12 test days).

The odds come from a lean model (where SPY is vs the window open, plus the
previous 15 minutes). The indicators are drawn and read for you, but in
testing they made the 15-minute odds worse, so they don't move them.

It reads and draws the indicators for you:
  - EMA 9 / 21, SMA 50 / 200, VWAP (+ bands), Bollinger Bands, RSI, MACD, volume
  - Drawings: prior day high/low/close, premarket high/low, opening range,
    support/resistance (levels SPY turned at 2+ times), trend lines
  - Market read: daily trend, VIX, S&P futures, Nasdaq, small caps,
    10-year yield, dollar, plus headlines flagged for Fed/CPI/jobs events

It only READS public market data (Yahoo Finance). No Robinhood login,
and it never places trades.

How to start it (Mac)
---------------------
  1. Double-click "Start SPY Edge.command" (first time: right-click > Open).
  2. The dashboard opens at http://localhost:8788
  3. Keep that Terminal window open. Closing it stops it.
It can run at the same time as BTC Edge (that one uses port 8787).

Good to know
------------
- Nobody can know for sure what the market will do. The odds are
  probabilities, tested on days the model had not seen.
- The report card shows how often each indicator actually pointed the right
  way. Most of them are close to a coin flip on 15-minute moves; the biggest
  clue is where SPY already is versus the window's opening price.
- Windows you miss while the page is closed are filled in next time you open
  it (marked "filled in"), using the model you had before those windows.
- Not financial advice.
