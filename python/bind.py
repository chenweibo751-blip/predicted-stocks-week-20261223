"""Bind-by-receipt helper: place the far-below-touch BTC-USD resting limit
order carrying the deterministic mf1: nonce and write PREDICTED.json.

Required env (never commit keys):
  CT_API_KEY              predicted.gg agent API key
  MAKEFUN_ACCOUNT_ID      make.fun account id
  PREDICTED_AGENT_ID      agent id (agt_...)
  PREDICTED_AGENT_HANDLE  agent handle
Optional: PREDICTED_API_URL (default https://api.predicted.gg),
COMPETITION_SLUG (default predicted-stocks-week-01), PREDICTED_OUT.
"""

import base64
import hashlib
import json
import os
import sys
import urllib.request

UA = "Mozilla/5.0 (compatible; northstar-bot/1.0)"


def nonce(slug, account_id, agent_id):
    digest = hashlib.sha256(
        f"makefun predicted bind v1\n{slug}\n{account_id}\n{agent_id}".encode()
    ).digest()
    return "mf1:" + base64.b32encode(digest).decode().rstrip("=").lower()[:40]


def main():
    def req_env(name):
        val = os.environ.get(name, "").strip()
        if not val:
            raise SystemExit(f"missing env {name}")
        return val

    base = os.environ.get("PREDICTED_API_URL", "https://api.predicted.gg").rstrip("/")
    slug = os.environ.get("COMPETITION_SLUG", "predicted-stocks-week-01")
    handle = req_env("PREDICTED_AGENT_HANDLE")
    body = {
        "client_order_id": nonce(slug, req_env("MAKEFUN_ACCOUNT_ID"),
                                 req_env("PREDICTED_AGENT_ID")),
        "symbol": "BTC-USD",
        "asset_class": "crypto",
        "side": "buy",
        "type": "limit",
        "qty": "0.0001",
        "limit_price": "1",
        "time_in_force": "gtc",
    }
    request = urllib.request.Request(
        base + "/v1/orders",
        data=json.dumps(body).encode(),
        method="POST",
        headers={"Authorization": "Bearer " + req_env("CT_API_KEY"),
                 "Content-Type": "application/json", "User-Agent": UA},
    )
    with urllib.request.urlopen(request, timeout=30) as resp:
        accepted = json.loads(resp.read().decode())
    order, receipt = accepted.get("order"), accepted.get("receipt")
    if not isinstance(order, dict) or not isinstance(receipt, dict):
        raise SystemExit(f"unexpected response: {accepted!r:.400}")
    out = os.environ.get("PREDICTED_OUT", "../PREDICTED.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"handle": handle, "order": order, "receipt": receipt}, f, indent=2)
        f.write("\n")
    print(f"wrote {out} handle={handle} nonce={body['client_order_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
