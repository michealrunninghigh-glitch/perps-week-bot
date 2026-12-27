import sys, math
sys.path.insert(0, "python")
from strategy import *

up = [100 * (1.002 ** i) for i in range(72)]
down = [100 * (0.998 ** i) for i in range(72)]
flat = [100.0] * 72
assert momentum_score(up) > 0.25, momentum_score(up)
assert momentum_score(down) < -0.25
assert abs(momentum_score(flat)) < 0.01
w = target_weights({"BTC-PERP.HYPERLIQUID": 1.0, "ETH-PERP.HYPERLIQUID": 1.0, "SOL-PERP.HYPERLIQUID": -1.0})
assert sum(abs(v) for v in w.values()) <= GROSS_CAP + 1e-9
assert all(abs(v) <= PER_SYMBOL_CAP + 1e-9 for v in w.values())
assert target_weights({"BTC-PERP.HYPERLIQUID": 0.1})["BTC-PERP.HYPERLIQUID"] == 0.0
assert day_action(0.007, 0) == "flatten_day"
assert day_action(-0.005, 0) == "flatten_day"
assert day_action(0, -0.02) == "stop_week"
assert day_action(0.001, -0.001) == "trade"
assert order_notional(100000, 0, 0.01) == 0.0          # inside band
assert order_notional(100000, 0, 0.5) == ORDER_CAP * 100000  # capped
assert order_notional(100000, 10000, -0.18) == -ORDER_CAP * 100000
assert tag("abcd1234", 7) == "mf1.abcd1234.7"
print("all strategy tests passed")
