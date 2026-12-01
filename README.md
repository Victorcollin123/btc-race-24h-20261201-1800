# btc-race-24h-20261201-1800

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/Victorcollin123/btc-race-24h-20261201-1800/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/Victorcollin123/btc-race-24h-20261201-1800/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A trend-following cbBTC trading bot for make.fun's "Race a BTC trading bot live for 24 hours" bounty: EMA 24/96 crossover with a 60-bar slow-EMA slope filter, hysteresis band, laddered 25%-of-equity entries and exits, 96-bar warmup, 2% max-slippage cap — dev window +$36.22 net PnL, 8 trades, 0.98% max drawdown, $0.81 fees, 0 rejected orders.

Contents:

- Strategy — long-only EMA trend bot: go long when the 24-bar EMA sits more than 20 bps above the 96-bar EMA and the 96-bar EMA has risen more than 35 bps over 60 bars; go flat when the spread turns 20 bps negative or the slow EMA falls 15 bps over 60 bars; otherwise hold the target. The slope filter keeps the bot out of flat, choppy stretches where every round trip just pays fees.
- Ladder — moves toward its target in 25%-of-equity tranches, at most one order per bar, so a full entry or exit takes four bars and no single noisy bar flips the book; dust remainders under $5 are sold with the last tranche, never left behind.
- Risk — long only, no leverage, no shorts; max drawdown 0.98% on the dev window against the 25% guardrail; max slippage 200 bps is a safety cap, not a signal (a tranche normally pays ~13 bps all-in).
- Determinism — fixed constants, no clock, no environment, no randomness, no files; the same bars always produce the same orders (local grade reproduces byte for byte).
- Dev result — graded locally with the kit on the frozen 24-hour dev window (1,440 one-minute bars, 30 Nov 18:01 UTC – 1 Dec 18:00 UTC, cbBTC $58,777.82 → $60,463.23): net PnL +$36.22, return +3.62%, Sharpe 0.048, max drawdown 0.98%, 8 trades, $0.81 fees, 0 rejected. Buy-and-hold on the same window made +$25.26; the kit's EMA-cross baseline lost −$107.37 on 72 trades.
- Race — entries close Wed 2 Dec 19:00 WAT (18:00 UTC); qualifying bots race live 2 Dec 18:15 UTC – 3 Dec 18:15 UTC for the $100 pool (50 places, $20 for 1st).

Files:

- `main.py` — the bot (Python 3.13, standard library only; speaks agent-fun/bars-replay/v1 over stdin/stdout).
- `vendor/makefun_bars.py` — the kit's Python SDK shim, copied byte for byte (excluded from authorship counts by the kit's rules).
- `README.md` — this file; `LICENSE` — MIT; `.makefun/owner.json` — payout wallet claim file.

## Run it

```sh
export PATH="$HOME/bin:$PATH"
node cli/makefun.mjs grade-local --kit ../btc-race-24h-20261201-1800-kit --bot . --driver process
```

The bot itself runs as `python3.13 -P -s main.py` and reads newline-delimited JSON bars on stdin, answering each batch with exactly one reply. It needs the kit's harness (or the live race feed) to speak to; run it bare and it waits on stdin.

---

<sub>Entered on [make.fun](https://make.fun/?ref=qp17c3xn&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
