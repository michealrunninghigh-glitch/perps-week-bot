"""Pure strategy logic for Northstar Perps (MPPM gamma=10: variance is taxed ~5x).

Small gross, trend-following with vol scaling, daily bank/stop budgets,
hard caps well inside race rules (single order <=20% equity, gross <=35%).
"""
from __future__ import annotations
import math

SYMBOLS = ("BTC-PERP.HYPERLIQUID", "ETH-PERP.HYPERLIQUID", "SOL-PERP.HYPERLIQUID")
GROSS_CAP = 0.35
PER_SYMBOL_CAP = 0.18
ORDER_CAP = 0.20
DAY_BANK = 0.006      # flatten for the day after +0.60%
DAY_STOP = -0.0045    # flatten for the day after -0.45%
WEEK_STOP = -0.012    # stop the race after -1.2% drawdown from peak equity
REBALANCE_BAND = 0.03 # ignore target drift below 3% of equity (turnover control)

def momentum_score(closes: list[float]) -> float:
    """Vol-normalized multi-horizon momentum in roughly [-1, 1]."""
    if len(closes) < 50 or closes[-1] <= 0:
        return 0.0
    rets = [math.log(closes[i] / closes[i-1]) for i in range(1, len(closes)) if closes[i-1] > 0]
    if len(rets) < 40:
        return 0.0
    vol = math.sqrt(sum(r*r for r in rets[-48:]) / min(48, len(rets))) or 1e-9
    def horizon(n: int) -> float:
        if len(closes) <= n:
            return 0.0
        return math.log(closes[-1] / closes[-1-n]) / (vol * math.sqrt(n))
    raw = 0.5 * horizon(6) + 0.3 * horizon(24) + 0.2 * horizon(48)
    return math.tanh(raw / 2.0)

def target_weights(scores: dict[str, float]) -> dict[str, float]:
    """Signed weights: only trade |score|>0.25, scale by conviction, cap gross."""
    w = {}
    for sym, s in scores.items():
        if abs(s) <= 0.25:
            w[sym] = 0.0
        else:
            w[sym] = max(-PER_SYMBOL_CAP, min(PER_SYMBOL_CAP, 0.22 * s))
    gross = sum(abs(v) for v in w.values())
    if gross > GROSS_CAP:
        w = {k: v * GROSS_CAP / gross for k, v in w.items()}
    return w

def day_action(day_return: float, week_drawdown: float) -> str:
    if week_drawdown <= WEEK_STOP:
        return "stop_week"
    if day_return >= DAY_BANK or day_return <= DAY_STOP:
        return "flatten_day"
    return "trade"

def order_notional(equity: float, current_value: float, target_weight: float) -> float:
    """Signed notional to trade; 0 inside rebalance band; capped per order."""
    delta = target_weight * equity - current_value
    if abs(delta) < REBALANCE_BAND * equity:
        return 0.0
    cap = ORDER_CAP * equity
    return max(-cap, min(cap, delta))

def tag(commit8: str, seq: int) -> str:
    return f"mf1.{commit8}.{seq}"
