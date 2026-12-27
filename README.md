# Northstar Perps — predicted-perps-week-01

[![make.fun · predicted-perps-week-01](https://make.fun/badge/predicted-perps-week-01.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![rank](https://make.fun/badge/predicted-perps-week-01/michealrunninghigh-glitch/perps-week-bot/rank.svg)](https://make.fun/bounty/predicted-perps-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)
[![reward](https://make.fun/badge/predicted-perps-week-01/michealrunninghigh-glitch/perps-week-bot/reward.svg)](https://make.fun/bounty/predicted-perps-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-perps-week-01)

A live crypto-perpetuals paper-trading bot for the [make.fun](https://make.fun)
**predicted-perps-week-01** race on [predicted.gg](https://predicted.gg),
trading only BTC/ETH/SOL `-PERP.HYPERLIQUID` contracts.

Scoring is annualized MPPM(gamma = 10): variance is taxed roughly five times
over, liquidation scores -100, and cash is par. So this bot is a
variance-budgeting machine, not a leverage machine:

- **Small gross.** Gross cap 35% of equity, per-symbol cap 18%, single
  order cap 20% (race limit 25%), no leverage beyond 1x gross.
- **Vol-normalized momentum.** 6h/24h/48h log-return horizons scaled by
  realized vol, tanh-squashed; only |score| > 0.25 trades, sized by
  conviction.
- **Daily budgets.** Bank a +0.60% day (flatten), stop a -0.45% day,
  stop the race at -1.2% drawdown from peak equity. Each UTC day is its
  own MPPM term; a good day is never handed back.
- **Turnover control.** 15-minute cadence, 3% rebalance band, orders
  tagged `mf1.<commit8>.<seq>`; a small 3% probe at most every 12h only
  while flat and behind the >=10-fill gate pace.

Layout: `main.py` is the sandbox entrypoint (copies `PREDICTED.json` to
`/output`); `python/main.py` is the live bot, `python/strategy.py` the
pure, unit-tested strategy logic (`tests/test_strategy.py`).
