"""Conecta el bot con el panel: una pasada del bot y el estado actualizado.

El panel lee state/dashboard_state.json, que se genera con la misma pasada que
opera. Asi el panel nunca muestra datos viejos ni inventados.

    python3 run_and_publish.py --symbol BTCUSDT
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bot  # noqa: E402
import crypto_core as cc  # noqa: E402
import pipeline as pl  # noqa: E402
import strategy as st  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from validate_strategy import ema_cross_trades  # noqa: E402

STATE_DIR = bot.STATE_DIR
DASH_STATE = os.path.join(STATE_DIR, "dashboard_state.json")


def build(symbol, replays=10000):
    """Estado completo del panel: mercado, pipeline, cartera y estrategia."""
    cfg = bot.load_config()
    led = bot.load_ledger()

    prices = {}
    for p in led.get("positions", []):
        try:
            import binance_feed as bf
            prices[p["symbol"]] = bf.price(p["symbol"])
        except Exception:
            pass

    run = pl.run_pass(symbol, days=45, replays=replays, dry_run=True)
    try:
        universe = pl.scan_universe(limit=8)
    except Exception as e:
        universe = {"error": str(e)[:200], "hits": [], "all": []}

    # la regla que el bot esta usando, medida sobre los ultimos 180 dias
    try:
        sess = st.load_sessions(symbol, 200)
        dm = build_day_map(st.daily_bars(symbol, 240))
        recent = [x for x in sess if x[0] >= (datetime.date.fromisoformat(sess[-1][0])
                                              - datetime.timedelta(days=180)).isoformat()]
        tr = ema_cross_trades(recent, dm, **bot.STRATEGY)
        strategy_view = {
            "regla": bot.STRATEGY,
            "operaciones": len(tr),
            "win_rate": round(sum(1 for t in tr if t["R"] > 0) / len(tr) * 100, 1) if tr else 0,
            "avg_R": round(sum(t["R"] for t in tr) / len(tr), 4) if tr else 0,
            "nota": "ultimos 180 dias, resultado bruto antes de comisiones",
        }
    except Exception as e:
        strategy_view = {"error": str(e)[:200]}

    return {
        "as_of": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "symbol": symbol,
        "pipeline": run,
        "universo": universe,
        "cartera": cc.portfolio_view(led, prices),
        "operaciones": led.get("trades", [])[-40:],
        "curva": led.get("equity_curve", [])[-200:],
        "config": cfg,
        "hoy": bot.today_summary(led),
        "estrategia": strategy_view,
        "posiciones": led.get("positions", []),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--replays", type=int, default=10000)
    ap.add_argument("--skip-bot", action="store_true", help="no opera, solo publica el estado")
    a = ap.parse_args()

    if not a.skip_bot:
        cfg = bot.load_config()
        res = bot.run_once(cfg, live=False)
        for line in res["log"]:
            print(line)
        print("bot: patrimonio %.6f USDT | %d operacion(es) hoy"
              % (res["equity"], res["today"]["trades"]))

    state = build(a.symbol, a.replays)
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = DASH_STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    os.replace(tmp, DASH_STATE)
    print("estado del panel escrito en %s" % DASH_STATE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
