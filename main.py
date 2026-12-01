"""cbBTC trend bot for make.fun btc-race-24h-20261201-1800.

Strategy (long-only, $1,000 paper, 1-minute cbBTC bars):
  * Two exponential moving averages of the close, fast 24 bars and slow 96 bars.
  * A hysteresis band on their spread plus a trend-slope filter on the slow EMA:
    go long only when the fast EMA sits more than 20 bps above the slow EMA
    AND the slow EMA itself has risen more than 35 bps over the last 60 bars;
    go flat when the spread turns more than 20 bps negative OR the slow EMA
    has fallen more than 15 bps over the last 60 bars. Otherwise hold the
    current target. The slope filter is what keeps the bot out of flat,
    choppy stretches, where every round trip just pays the ~26 bps of fees,
    slippage and impact and wins nothing.
  * Ladder in and out in 25%-of-equity tranches, at most one order per bar,
    so a full entry or exit takes four bars and a single noisy bar can never
    flip the whole book. No order is ever sent while warming up, before 96
    bars of history exist, or on a batch that carries no fresh CBBTC bar.
  * max_slippage_bps is 200 (2%): far above the ~13 bps a tranche normally
    pays, so it only ever binds on a genuine 1-minute dislocation.

Everything is deterministic: fixed constants, no clock, no environment, no
randomness, no files. The same bars always produce the same orders.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# Strategy constants (all in bars / basis points / fractions of equity).
FAST_N = 24
SLOW_N = 96
WARMUP_BARS = 96          # bars of history before the first order
SLOPE_LOOKBACK = 60       # bars over which the slow EMA must trend
SPREAD_ENTER_BPS = 20     # fast-over-slow spread that arms a long
SPREAD_EXIT_BPS = -20     # fast-under-slow spread that flattens
SLOPE_ENTER_BPS = 35     # slow-EMA rise over SLOPE_LOOKBACK that arms a long
SLOPE_EXIT_BPS = -15      # slow-EMA fall over SLOPE_LOOKBACK that flattens
STEP = 0.25               # max weight moved per bar (ladder tranche)
MAX_SLIPPAGE_BPS = 200    # 2%: a safety cap, not a trading signal


class TrendBot:
    """Keeps the EMA state and turns each fresh bar into at most one order."""

    def __init__(self):
        self.closes = []          # closes seen, as floats (scaled prices)
        self.fast_ema = None      # EMA(FAST_N) of closes
        self.slow_ema = None      # EMA(SLOW_N) of closes
        self.slow_history = []    # slow EMA value after each bar
        self.target = 0.0         # desired weight: 0.0 flat, 1.0 fully long
        self.bars_seen = 0

    def _update(self, close):
        """Fold one close into both EMAs."""
        self.closes.append(close)
        if self.fast_ema is None:
            self.fast_ema = close
            self.slow_ema = close
        else:
            fa = 2.0 / (FAST_N + 1)
            sa = 2.0 / (SLOW_N + 1)
            self.fast_ema = fa * close + (1.0 - fa) * self.fast_ema
            self.slow_ema = sa * close + (1.0 - sa) * self.slow_ema
        self.slow_history.append(self.slow_ema)

    def _decide_target(self):
        """Target weight from the EMA spread and the slow EMA's slope."""
        spread_bps = (self.fast_ema / self.slow_ema - 1.0) * 10000.0
        slow_now = self.slow_history[-1]
        slow_then = self.slow_history[-1 - SLOPE_LOOKBACK]
        slope_bps = (slow_now / slow_then - 1.0) * 10000.0
        if spread_bps > SPREAD_ENTER_BPS and slope_bps > SLOPE_ENTER_BPS:
            return 1.0
        if spread_bps < SPREAD_EXIT_BPS or slope_bps < SLOPE_EXIT_BPS:
            return 0.0
        return self.target

    def on_batch(self, state, batch):
        # Only a batch carrying a fresh CBBTC bar moves the strategy.
        bar = None
        for candidate in batch["bars"]:
            if candidate["symbol"] == SYMBOL:
                bar = candidate
                break
        if bar is None:
            return []
        close = float(int(bar["c"]))
        self._update(close)
        self.bars_seen += 1

        # No trading while warming up or before the EMAs have settled.
        if state.warming_up or self.bars_seen < WARMUP_BARS:
            return []
        if len(self.slow_history) <= SLOPE_LOOKBACK:
            return []

        self.target = self._decide_target()

        held = state.positions.get(SYMBOL)
        held_qty = held.qty if held else 0
        held_value = state.value(SYMBOL, held_qty) if held_qty else 0
        equity = state.equity
        if equity <= 0:
            return []
        weight = held_value / float(equity)

        # Ladder toward the target, at most STEP of equity per bar.
        if self.target > weight:
            new_weight = min(self.target, weight + STEP)
        elif self.target < weight:
            new_weight = max(self.target, weight - STEP)
        else:
            return []

        if new_weight > weight:
            # Buy: spend (new_weight - weight) * equity, capped by cash and
            # by the max-weight room the harness reports.
            spend = int((new_weight - weight) * equity)
            spend = min(spend, state.cash, state.weight_room(SYMBOL))
            if spend < int(state.hello["fees"]["min_notional_quote_units"]):
                return []
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": spend,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]

        # Sell: shed (weight - new_weight) / weight of the position. When
        # the target is flat, sell the whole position in one order instead
        # of truncating a dust remainder into an extra trade.
        if held_qty <= 0 or weight <= 0.0:
            return []
        if new_weight == 0.0:
            qty = held_qty
        else:
            fraction = (weight - new_weight) / weight
            qty = int(held_qty * fraction)
            # Never leave a dust remainder behind: if what is left is
            # worth under $5, sell the whole position in this order.
            if state.value(SYMBOL, held_qty - qty) < 5_000_000:
                qty = held_qty
        if qty <= 0:
            return []
        # A sell below the minimum notional is rejected unless it empties
        # the position, so empty it instead of sending a dust order.
        if state.value(SYMBOL, qty) < int(state.hello["fees"]["min_notional_quote_units"]):
            qty = held_qty
        return [{
            "side": "sell",
            "symbol": SYMBOL,
            "qty": qty,
            "max_slippage_bps": MAX_SLIPPAGE_BPS,
        }]


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
