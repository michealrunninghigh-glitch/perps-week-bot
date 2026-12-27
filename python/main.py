"""Northstar Perps live bot for predicted-perps-week-01.

Env: CT_API_KEY (agent key), COMMIT8 (submitted commit first 8 hex),
STATE_FILE, LOG_FILE optional. Prices: Hyperliquid public mids + candle history.
Orders: market, asset_class crypto, client_order_id mf1.<commit8>.<seq>.
"""
from __future__ import annotations
import json, os, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from strategy import SYMBOLS, momentum_score, target_weights, day_action, order_notional, tag

API = "https://api.predicted.gg"
HL = "https://api.hyperliquid.xyz/info"
KEY = os.environ["CT_API_KEY"]
COMMIT8 = os.environ.get("COMMIT8", "00000000")
STATE = Path(os.environ.get("STATE_FILE", "/home/hatch/workspace/makefun/perpsweek-state.json"))

def log(msg: str) -> None:
    print(time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), msg, flush=True)

def http(url: str, data=None, auth=False, tries=3):
    if url.startswith(API):
        # predicted.gg drops urllib connections (IncompleteRead/RemoteDisconnected
        # on /v1/orders); curl is the reliable transport there.
        for i in range(tries):
            cmd = ["curl", "-s", "-A", "northstar-perps", "-H", "Content-Type: application/json"]
            if auth:
                cmd += ["-H", "Authorization: Bearer " + KEY]
            if data is not None:
                cmd += ["-X", "POST", "-d", json.dumps(data)]
            cmd.append(url)
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout
                return json.loads(out)
            except Exception as exc:
                log(f"http retry {i} {url} {type(exc).__name__}")
                time.sleep(2 * (i + 1))
        return None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                method="POST" if data is not None else "GET",
                headers={"User-Agent": "northstar-perps", "Content-Type": "application/json",
                         **({"Authorization": "Bearer " + KEY} if auth else {})})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode())
        except Exception as exc:  # IncompleteRead etc: retry fresh connection
            log(f"http retry {i} {url} {type(exc).__name__}")
            time.sleep(2 * (i + 1))
    return None

def closes(coin: str) -> list[float]:
    end = int(time.time() * 1000)
    d = http(HL, {"type": "candleSnapshot", "req": {"coin": coin, "interval": "1h",
             "startTime": end - 72 * 3600_000, "endTime": end}})
    if not isinstance(d, list):
        return []
    return [float(c["c"]) for c in d]

def parse_positions(pos_doc) -> dict:
    # API shape is {"as_of": ..., "items": [...]}; tolerate the older
    # {"positions": [...]} wrapper and a bare list too.
    if isinstance(pos_doc, dict):
        items = pos_doc.get("items", pos_doc.get("positions", []))
    else:
        items = pos_doc
    positions = {}
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        q = float(it.get("qty") or it.get("quantity") or 0)
        if q:
            positions[str(it.get("symbol"))] = q
    return positions

def load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {"seq": 0, "peak_equity": 0.0, "day": "", "day_start_equity": 0.0}

def save_state(s: dict) -> None:
    STATE.write_text(json.dumps(s))

def main() -> None:
    state = load_state()
    while True:
        try:
            acct = http(API + "/v1/account", auth=True) or {}
            equity = float(acct.get("equity") or 0)
            if equity <= 0:
                log("no equity read; wait"); time.sleep(300); continue
            today = time.strftime("%Y-%m-%d", time.gmtime())
            if state["day"] != today:
                state["day"] = today; state["day_start_equity"] = equity
            state["peak_equity"] = max(state["peak_equity"], equity)
            day_ret = equity / state["day_start_equity"] - 1 if state["day_start_equity"] else 0
            dd = equity / state["peak_equity"] - 1 if state["peak_equity"] else 0
            action = day_action(day_ret, dd)
            positions = parse_positions(http(API + "/v1/positions", auth=True) or {})
            scores, prices = {}, {}
            for sym in SYMBOLS:
                coin = sym.split("-")[0]
                cs = closes(coin)
                if cs:
                    prices[sym] = cs[-1]; scores[sym] = momentum_score(cs)
            targets = target_weights(scores) if action == "trade" else {s: 0.0 for s in SYMBOLS}
            # Fill-gate pace: if flat and behind, one small probe per 12h (max seq 14)
            if action == "trade" and scores and all(v == 0 for v in targets.values()) \
               and not positions and state["seq"] < 14 \
               and time.time() - state.get("last_probe", 0) > 12 * 3600:
                best = max(scores, key=lambda s: abs(scores[s]))
                targets[best] = 0.03 if scores[best] >= 0 else -0.03
                state["last_probe"] = time.time()
                log(f"probe {best} target={targets[best]}")
            log(f"equity={equity:.2f} day={day_ret:.4f} dd={dd:.4f} action={action} scores={ {k: round(v,3) for k,v in scores.items()} } pos={positions}")
            for sym in SYMBOLS:
                if sym not in prices:
                    continue
                cur = positions.get(sym, 0.0) * prices[sym]
                # flatten actions bypass the rebalance band
                delta = (targets.get(sym, 0.0) * equity - cur) if action != "trade" else order_notional(equity, cur, targets.get(sym, 0.0))
                if abs(delta) < 50:
                    continue
                state["seq"] += 1
                order = {"client_order_id": tag(COMMIT8, state["seq"]), "symbol": sym,
                         "asset_class": "crypto", "side": "buy" if delta > 0 else "sell",
                         "type": "market", "time_in_force": "gtc"}
                if delta > 0:
                    order["notional"] = f"{delta:.2f}"
                else:
                    # perp qty increment is 0.0001; floor to 4dp
                    order["qty"] = f"{int(abs(delta)/prices[sym]*10000)/10000:.4f}"
                save_state(state)
                resp = http(API + "/v1/orders", order, auth=True)
                log(f"order {order['client_order_id']} {order['side']} {sym} notional={delta:.0f} resp={str(resp)[:160]}")
            save_state(state)
        except Exception as exc:
            log(f"loop error {type(exc).__name__}: {exc}")
        time.sleep(900)  # 15-minute cadence: turnover control

if __name__ == "__main__":
    main()
