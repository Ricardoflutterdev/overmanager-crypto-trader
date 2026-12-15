"""Ejecuta el bot cripto en automatico, en modo papel por defecto.

Cada pasada:
  1. lee el estado de la cuenta y las reglas de riesgo
  2. para cada par permitido, busca la entrada segun la estrategia validada
  3. si hay entrada y el riesgo la aprueba, abre la posicion (en papel)
  4. revisa las posiciones abiertas: si toco el stop o el objetivo, las cierra
  5. escribe el estado para el dashboard

    python3 bot.py --once            # una pasada
    python3 bot.py --loop            # cada 5 minutos, para siempre
    python3 bot.py --once --live     # con API key y --live, manda ordenes reales
"""
import argparse
import datetime
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import binance_feed as bf  # noqa: E402
import crypto_core as cc  # noqa: E402
import strategy as st  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from validate_strategy import ema_cross_trades, accounting  # noqa: E402

STATE_DIR = os.path.join(HERE, "state")
LEDGER = os.path.join(STATE_DIR, "ledger.json")
CONFIG = os.path.join(STATE_DIR, "config.json")
DEFAULT_CONFIG = os.path.join(HERE, "config.default.json")

# La regla validada. Salio de optimize.py + validate_final.py, con validacion
# fuera de muestra. Los numeros estan en docs/RESULTADOS.md y en results/.
# Cambiar estos numeros exige volver a correr los dos scripts y actualizar el doc.
STRATEGY = {
    "fast": 21, "slow": 55, "exit_r": 3.0, "atr_mult": 1.0,
    "max_hold": 96, "trend_ma": 20,
}


def load_config():
    cfg = {}
    with open(DEFAULT_CONFIG, encoding="utf-8") as fh:
        cfg.update(json.load(fh))
    if os.path.exists(CONFIG):
        try:
            with open(CONFIG, encoding="utf-8") as fh:
                cfg.update(json.load(fh))
        except (OSError, ValueError):
            pass
    return cfg


def load_ledger():
    if os.path.exists(LEDGER):
        try:
            with open(LEDGER, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    return {"cash": load_config()["budget_usdt"], "positions": [], "trades": [],
            "realized_pnl": 0.0, "equity_curve": [], "created_at": datetime.datetime.utcnow().isoformat()}


def save_ledger(led):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = LEDGER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(led, fh, indent=2)
    os.replace(tmp, LEDGER)


def manage_open_positions(led, cfg, log):
    """Cierra posiciones en papel que tocaron el stop o el objetivo."""
    closed = []
    for p in list(led.get("positions", [])):
        sym = p["symbol"]
        try:
            price = bf.price(sym)
        except Exception as e:
            log.append("no se pudo leer el precio de %s: %s" % (sym, e))
            continue
        p["last_price"] = price
        reason = None
        if price <= p.get("stop", 0):
            reason = "stop"
        elif price >= p.get("target", float("inf")):
            reason = "objetivo"
        if not reason:
            continue
        pnl = (price - p["entry"]) * p["qty"]
        led["cash"] = round(led.get("cash", 0) + price * p["qty"], 6)
        led["realized_pnl"] = round(led.get("realized_pnl", 0) + pnl, 6)
        led["positions"] = [x for x in led["positions"] if x is not p]
        for t in led.get("trades", []):
            if t.get("status") == "open" and t.get("symbol") == sym and t.get("opened") == p.get("opened"):
                t["status"] = "closed"
                t["close_reason"] = reason
                t["close_price"] = price
                t["pnl_usdt"] = round(pnl, 6)
                t["closed_at"] = datetime.datetime.utcnow().isoformat()
        closed.append({"symbol": sym, "reason": reason, "price": price, "pnl_usdt": round(pnl, 6)})
        log.append("cerrada %s en %s por %s: %+.4f USDT" % (sym, price, reason, pnl))
    return closed


def risk_gate(order, plan, cfg, led, today):
    """Las reglas de riesgo, con el vocabulario del repo day-trader-skill."""
    reasons, warns = [], []
    qty = float(order["qty"])
    notional = qty * plan["entry"]
    risk = plan["entry"] - plan["stop"]
    max_loss = qty * risk
    budget = cfg["budget_usdt"]
    cash = led.get("cash", 0)

    if qty <= 0:
        reasons.append("formato: cantidad invalida")
    if notional < cfg["min_order_usdt"]:
        reasons.append("tamano: %.2f USDT bajo el minimo de %.2f" % (notional, cfg["min_order_usdt"]))
    if notional > cash:
        reasons.append("efectivo: %.2f USDT de compra contra %.2f disponibles" % (notional, cash))
    if notional > budget * cfg["max_position_pct"] / 100.0:
        reasons.append("posicion: %.2f USDT sobre el %.0f%% del presupuesto"
                       % (notional, cfg["max_position_pct"]))
    if cfg.get("require_stop") and not plan.get("stop"):
        reasons.append("stop: el plan no trae stop")
    if plan.get("reward_risk", 0) < cfg["min_reward_risk"]:
        reasons.append("riesgo/beneficio: %.2f bajo el minimo %.2f"
                       % (plan["reward_risk"], cfg["min_reward_risk"]))
    if max_loss > cfg["max_loss_per_trade_usdt"] + 1e-9:
        reasons.append("perdida: %.4f USDT en el stop sobre el maximo %.4f"
                       % (max_loss, cfg["max_loss_per_trade_usdt"]))
    if today.get("loss_usdt", 0) + max_loss > cfg["max_daily_loss_usdt"] + 1e-9:
        reasons.append("perdida diaria: %.4f USDT con esta operacion sobre el maximo %.4f"
                       % (today.get("loss_usdt", 0) + max_loss, cfg["max_daily_loss_usdt"]))
    if today.get("trades", 0) >= cfg["max_trades_per_day"]:
        reasons.append("limite diario: ya hubo %d operaciones" % today.get("trades", 0))
    held = sum(p["qty"] for p in led.get("positions", []) if p["symbol"] == order["symbol"])
    if held > 1e-9:
        reasons.append("duplicado: ya hay %.8f %s en cartera" % (held, order["symbol"]))
    equity = cash + sum(p.get("cost_usdt", 0) for p in led.get("positions", []))
    if equity > 0 and led.get("peak_equity"):
        dd = (led["peak_equity"] - equity) / led["peak_equity"] * 100
        if dd > cfg["max_drawdown_pct"]:
            reasons.append("drawdown: %.1f%% desde el maximo, por encima del %.0f%% permitido"
                           % (dd, cfg["max_drawdown_pct"]))
    if not cfg.get("paper", True):
        warns.append("CUENTA REAL: estas ordenes mueven dinero")
    return {"verdict": "PASS" if not reasons else "BLOCK", "reasons": reasons, "warnings": warns,
            "max_loss_usdt": round(max_loss, 6), "notional_usdt": round(notional, 6)}


def size_from_plan(plan, cfg, filters, equity):
    """Tamano por riesgo: el maximo de perdida por trade, en la unidad minima del par."""
    risk_per_unit = plan["entry"] - plan["stop"]
    if risk_per_unit <= 0:
        raise ValueError("riesgo no positivo")
    max_loss = cfg["max_loss_per_trade_usdt"]
    qty = max_loss / risk_per_unit
    step = filters.get("step_size") or 0.00001
    qty = (qty // step) * step
    notional = qty * plan["entry"]
    if notional > cfg["max_order_usdt"]:
        qty = (cfg["max_order_usdt"] / plan["entry"] // step) * step
        notional = qty * plan["entry"]
    if notional > equity * cfg["max_position_pct"] / 100.0:
        qty = (equity * cfg["max_position_pct"] / 100.0 / plan["entry"] // step) * step
        notional = qty * plan["entry"]
    return {"qty": round(qty, 8), "notional": round(notional, 4),
            "max_loss_usdt": round(qty * risk_per_unit, 6), "step_size": step}


def today_summary(led):
    day = datetime.datetime.utcnow().date().isoformat()
    trades = [t for t in led.get("trades", []) if t.get("date") == day]
    return {"date": day, "trades": len(trades),
            "loss_usdt": sum(abs(t.get("pnl_usdt", 0)) for t in trades if t.get("pnl_usdt", 0) < 0),
            "pnl_usdt": sum(t.get("pnl_usdt", 0) for t in trades)}


def run_once(cfg, live=False, log=None):
    log = log if log is not None else []
    led = load_ledger()
    today = today_summary(led)

    # 1) revisar lo que ya esta abierto
    manage_open_positions(led, cfg, log)

    # 2) buscar entradas nuevas
    equity = led.get("cash", 0) + sum(p.get("cost_usdt", 0) for p in led.get("positions", []))
    opened = []
    for sym in cfg.get("symbols", ["BTCUSDT"]):
        if any(p["symbol"] == sym for p in led.get("positions", [])):
            continue
        if today.get("trades", 0) >= cfg["max_trades_per_day"]:
            break
        try:
            sess = st.load_sessions(sym, 60)
            dm = build_day_map(st.daily_bars(sym, 100))
            today_bars = cc.today_bars(sym)
        except Exception as e:
            log.append("%s: no se pudieron descargar los datos (%s)" % (sym, e))
            continue
        if not today_bars:
            continue
        # se arma el "dia" en curso como una sesion mas, para que la regla aplique igual
        sess_all = sess + [(today_bars[0]["date"], today_bars)]
        dm[today_bars[0]["date"]] = dm.get(today_bars[0]["date"]) or {}
        try:
            tr = ema_cross_trades(sess_all[-1:], dm, **STRATEGY)
        except Exception as e:
            log.append("%s: la regla fallo (%s)" % (sym, e))
            continue
        if not tr:
            continue
        t = tr[0]
        plan = {"symbol": sym, "side": "buy", "date": t["date"], "setup": "ema_cross",
                "entry": round(t["entry"], 2), "stop": round(t["stop"], 2),
                "target": round(t["target"], 2),
                "risk_per_share": round(t["entry"] - t["stop"], 4),
                "reward_risk": round((t["target"] - t["entry"]) / max(t["entry"] - t["stop"], 1e-9), 2),
                "created_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")}
        try:
            filters = bf.exchange_filters(sym)
        except Exception as e:
            log.append("%s: no se pudieron leer los filtros (%s)" % (sym, e))
            continue
        sizing = size_from_plan(plan, cfg, filters, equity)
        order = {"symbol": sym, "side": "buy", "qty": sizing["qty"], "type": "market"}
        verdict = risk_gate(order, plan, cfg, led, today)
        if verdict["verdict"] != "PASS":
            log.append("%s BLOQUEADO: %s" % (sym, "; ".join(verdict["reasons"])))
            continue
        # ejecutar
        if live and cfg.get("paper") is False:
            try:
                res = bf.place_order(sym, "buy", sizing["qty"])
                log.append("%s ORDEN REAL enviada: %s" % (sym, res))
                opened.append({"symbol": sym, "mode": "real", "respuesta": res})
                continue
            except Exception as e:
                log.append("%s fallo la orden real: %s" % (sym, e))
                continue
        cost = sizing["notional"]
        led["cash"] = round(led.get("cash", 0) - cost, 6)
        now = datetime.datetime.utcnow().isoformat()
        led.setdefault("positions", []).append({
            "symbol": sym, "qty": sizing["qty"], "entry": plan["entry"],
            "stop": plan["stop"], "target": plan["target"], "cost_usdt": cost,
            "max_loss_usdt": sizing["max_loss_usdt"], "opened": now,
            "date": plan["date"], "status": "open"})
        led.setdefault("trades", []).append({
            "date": plan["date"], "symbol": sym, "side": "buy", "qty": sizing["qty"],
            "entry": plan["entry"], "stop": plan["stop"], "target": plan["target"],
            "cost_usdt": cost, "max_loss_usdt": sizing["max_loss_usdt"],
            "reward_risk": plan["reward_risk"], "pnl_usdt": 0.0, "status": "open",
            "opened": now, "notional": cost, "mode": "real" if live else "papel"})
        log.append("%s ABIERTO en papel: %.8f a %.2f, stop %.2f, objetivo %.2f, riesgo max %.4f USDT"
                   % (sym, sizing["qty"], plan["entry"], plan["stop"], plan["target"],
                      sizing["max_loss_usdt"]))
        opened.append({"symbol": sym, "mode": "papel", "plan": plan, "sizing": sizing})
        today = today_summary(led)

    # 3) curva de patrimonio
    equity_now = led.get("cash", 0) + sum(p.get("cost_usdt", 0) for p in led.get("positions", []))
    for p in led.get("positions", []):
        if p.get("last_price"):
            equity_now += (p["last_price"] - p["entry"]) * p["qty"]
    led["peak_equity"] = max(led.get("peak_equity", 0), equity_now)
    led.setdefault("equity_curve", []).append(
        {"at": datetime.datetime.utcnow().isoformat(), "equity": round(equity_now, 6)})
    led["equity_curve"] = led["equity_curve"][-500:]
    led["start_equity"] = led.get("start_equity", cfg["budget_usdt"])
    save_ledger(led)
    return {"abiertas": opened, "log": log, "equity": round(equity_now, 6),
            "cash": round(led.get("cash", 0), 6), "today": today_summary(led)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--live", action="store_true", help="permite ordenes reales")
    a = ap.parse_args()
    cfg = load_config()
    if a.live and cfg.get("paper", True):
        print("AVISO: --live pedido pero la config sigue en paper. Pon paper=false en state/config.json")
    if a.loop:
        while True:
            res = run_once(cfg, live=a.live)
            print(json.dumps(res["log"], indent=1))
            time.sleep(a.interval)
    else:
        res = run_once(cfg, live=a.live)
        for line in res["log"]:
            print(line)
        print("---")
        print("patrimonio: %.6f USDT | efectivo: %.6f | hoy: %d operacion(es)"
              % (res["equity"], res["cash"], res["today"]["trades"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
