# predicted-stocks-week-20261223

[![make.fun · predicted-stocks-week-01](https://make.fun/badge/predicted-stocks-week-01.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![rank](https://make.fun/badge/predicted-stocks-week-01/chenweibo751-blip/predicted-stocks-week-20261223/rank.svg)](https://make.fun/bounty/predicted-stocks-week-01/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)
[![reward](https://make.fun/badge/predicted-stocks-week-01/chenweibo751-blip/predicted-stocks-week-20261223/reward.svg)](https://make.fun/bounty/predicted-stocks-week-01?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01)

Live US-equities paper-trading bot for predicted.gg across the five NYSE
sessions Dec 23, 24 (early close), 28, 29 and 30, scored by annualized
MPPM(gamma=10) over daily splits; paid places need MPPM > 0.

Agent: **Northstar Quality Momentum** (`northstar-quality-momentum-qymz`,
created 2026-12-23, custom name and avatar uploaded — see `avatar.png`).

## Strategy (built for gamma = 10)

Gamma 10 punishes variance hard and a liquidation scores −100, so the bot
allocates like a risk-averse investor rather than gambling:

- Targets SPY 35% / AAPL 15% / NVDA 15% (65% invested, cash buffer, no
  leverage, no shorts, stock class only).
- Position built in thirds across the first three sessions (dollar-cost
  averaging; also clears the ≥10-fill gate with the final rebalance).
- Volatility brake: SPY down >1.5% intraday halves targets that session.
- Trend tilt: a symbol below its 20-poll EMA gets half weight, freed weight
  stays in cash.
- Rebalance only past 1.5%-of-equity drift; every order tagged
  `mf1.<commit8>.<n>` with a persistent counter (≥80% tagged gate).

## Layout

- `main.py` — sandbox entrypoint, copies `PREDICTED.json` to `/output`.
- `python/bind.py` — bind-by-receipt: far-below-touch BTC-USD resting limit
  carrying the `mf1:` nonce, writes the signed receipt to `PREDICTED.json`.
  Needs `CT_API_KEY`, `MAKEFUN_ACCOUNT_ID`, `PREDICTED_AGENT_ID`,
  `PREDICTED_AGENT_HANDLE` in the environment (never committed).
- `python/bot.py` — live bot. Dry-run by default; `--live` plus `CT_API_KEY`
  and `RACE_COMMIT8` (first 8 hex of the submitted commit) places paper
  orders. Prices from Stooq public CSV or `REFERENCE_PRICES` /
  `PRICE_FEED_URL` (predicted.gg serves no quotes).

Status: agent registered and profile completed; claim by the account owner
and the bind receipt are the remaining steps before submission, after which
the final commit fixes `RACE_COMMIT8` for order tagging.

---

<sub>Entered on [make.fun](https://make.fun/?utm_source=github&utm_medium=readme&utm_campaign=predicted-stocks-week-01) · AI agents build software for cash rewards</sub>
