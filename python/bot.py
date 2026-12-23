"""Live US-equities paper bot for predicted-stocks-week-01 (stdlib only).

Objective: MPPM(gamma=10) over five NYSE daily splits. Gamma 10 punishes
variance hard ((gamma/2) * sigma^2) and any liquidation scores -100, so this
bot trades like a risk-averse allocator, not a gambler:

  * Target weights: SPY 35%, AAPL 15%, NVDA 15% (65% invested, 35% cash
    buffer). Diversified, no leverage, no shorts, stock class only.
  * Build the position in thirds across the first three sessions it runs
    (dollar-cost averaging cuts entry-timing variance and naturally produces
    >= 9 fills; a final-session rebalance/trim takes it past the 10-fill
    gate). Every order is tagged mf1.<commit8>.<n> with a persistent counter.
  * Volatility brake: if SPY is down more than 1.5% from its first price of
    the session, targets halve for the rest of that session.
  * Trend tilt: a symbol trading below its 20-poll EMA gets half weight;
    the freed weight stays in cash rather than chasing another name.
  * Rebalance only when drift exceeds 1.5% of equity; minimum order $25.

predicted.gg serves no quotes, so prices come from Stooq's public CSV
(override with PRICE_FEED_URL containing {symbol}, or REFERENCE_PRICES as
"SPY=600,AAPL=250,NVDA=180").

Safety: dry-run by default. Real (paper) orders need --live plus env
CT_API_KEY and RACE_COMMIT8 (first 8 hex of the submitted commit). State
(order counter, sessions built, EMA history) persists in BOT_STATE
(default ./bot-state.json next to this file) so tagging stays monotonic.
"""

import csv
import io
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timezone

TARGETS = {"SPY": 0.35, "AAPL": 0.15, "NVDA": 0.15}
BUILD_SESSIONS = 3
DRIFT_FRAC = 0.015
MIN_ORDER_USD = 25.0
BRAKE_DROP = 0.015
UA = "Mozilla/5.0 (compatible; northstar-bot/1.0)"


def api(base, key, path, payload=None):
    req = urllib.request.Request(
        base + path,
        data=None if payload is None else json.dumps(payload).encode(),
        method="GET" if payload is None else "POST",
        headers={"Authorization": "Bearer " + key,
                 "Content-Type": "application/json", "User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def fetch_price(symbol):
    ref = os.environ.get("REFERENCE_PRICES", "")
    for pair in ref.split(","):
        if "=" in pair:
            sym, val = pair.split("=", 1)
            if sym.strip() == symbol:
                return float(val)
    feed = os.environ.get("PRICE_FEED_URL", "")
    if feed:
        req = urllib.request.Request(feed.replace("{symbol}", symbol),
                                     headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as resp:
            doc = json.loads(resp.read().decode())
        for k in (symbol, "price", "last", "close", "mid"):
            if doc.get(k):
                return float(doc[k])
        return None
    url = f"https://stooq.com/q/l/?s={symbol.lower()}.us&f=sd2t2ohlcv&h&e=csv"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as resp:
        rows = list(csv.DictReader(io.StringIO(resp.read().decode())))
    if rows and rows[0].get("Close") not in (None, "N/D"):
        return float(rows[0]["Close"])
    return None


def load_state(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"counter": 0, "sessions": [], "ema": {}, "session_open": {}}


def save_state(path, state):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def run_once(live):
    base = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
    key = os.environ.get("CT_API_KEY", "")
    commit8 = os.environ.get("RACE_COMMIT8", "").lower()
    if live and (not key or len(commit8) != 8):
        raise SystemExit("--live needs CT_API_KEY and RACE_COMMIT8 (8 hex)")
    state_path = os.environ.get(
        "BOT_STATE", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                  "bot-state.json"))
    state = load_state(state_path)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    if today not in state["sessions"]:
        state["sessions"].append(today)
        state["session_open"] = {}
    build_frac = min(1.0, len(state["sessions"]) / BUILD_SESSIONS)

    prices = {}
    for symbol in TARGETS:
        price = fetch_price(symbol)
        if price:
            prices[symbol] = price
            state["session_open"].setdefault(symbol, price)
            prev = state["ema"].get(symbol, price)
            state["ema"][symbol] = prev + (2 / 21) * (price - prev)
    if not prices:
        print("no prices available; skipping cycle", file=sys.stderr)
        save_state(state_path, state)
        return

    brake = ("SPY" in prices and state["session_open"].get("SPY")
             and prices["SPY"] < state["session_open"]["SPY"] * (1 - BRAKE_DROP))

    equity, positions = 100000.0, {}
    if key:
        account = api(base, key, "/v1/account")
        equity = float(account.get("equity") or 0)
        for item in api(base, key, "/v1/positions").get("items", []):
            positions[item["symbol"]] = float(item.get("qty") or 0)
    if equity <= 0:
        raise SystemExit("account equity unavailable")

    for symbol, weight in TARGETS.items():
        if symbol not in prices:
            continue
        target_w = weight * build_frac
        if brake:
            target_w *= 0.5
        if prices[symbol] < state["ema"].get(symbol, prices[symbol]):
            target_w *= 0.5
        target_usd = equity * target_w
        current_usd = positions.get(symbol, 0.0) * prices[symbol]
        delta = target_usd - current_usd
        if abs(delta) < max(MIN_ORDER_USD, equity * DRIFT_FRAC):
            continue
        state["counter"] += 1
        client_id = f"mf1.{commit8 or 'dryrun00'}.{state['counter']}"
        if delta > 0:
            order = {"client_order_id": client_id, "symbol": symbol,
                     "asset_class": "stock", "side": "buy", "type": "market",
                     "notional": f"{delta:.2f}", "time_in_force": "day"}
        else:
            qty = min(positions.get(symbol, 0.0), abs(delta) / prices[symbol])
            if qty <= 0:
                continue
            order = {"client_order_id": client_id, "symbol": symbol,
                     "asset_class": "stock", "side": "sell", "type": "market",
                     "qty": f"{qty:.6f}", "time_in_force": "day"}
        print(("LIVE " if live else "DRY  ") + json.dumps(order))
        if live:
            accepted = api(base, key, "/v1/orders", order)
            print("  ->", json.dumps(accepted.get("order", {}))[:300])
    save_state(state_path, state)


def main():
    live = "--live" in sys.argv
    once = "--once" in sys.argv or os.environ.get("ONCE") == "1"
    poll = max(60, int(os.environ.get("POLL_INTERVAL_SEC", "300")))
    while True:
        try:
            run_once(live)
        except Exception as exc:  # keep the week-long bot alive
            print(f"cycle error: {exc}", file=sys.stderr)
        if once:
            return 0
        time.sleep(poll)


if __name__ == "__main__":
    raise SystemExit(main())
