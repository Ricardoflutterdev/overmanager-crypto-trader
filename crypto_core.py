"""Motor cripto del PoC: reutiliza el algebra del repo day-trader-skill sobre datos de Binance.

Se reusan tal cual las funciones puras del repo (sin modificarlas):
  - scan.rsi, scan.find_setups        -> deteccion de setups sobre cierres diarios
  - exit.compute                      -> stop, objetivo y riesgo (misma regla de 2R)
  - tm.build_pool, tm.simulate        -> el Time Machine (Monte Carlo) intacto
  - tm.history_replay, tm.verdict     -> la historia real de la regla y el veredicto

Lo unico que cambia es la "sesion": cripto opera 24/7, asi que la sesion es
un dia UTC completo (288 barras de 5 minutos) en vez de la sesion NYSE.
"""
import datetime
import importlib.util
import json
import os
import statistics
import sys

REPO = "/workspace/repos/day-trader-skill"
STATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "state")

# Sesion cripto: dia UTC de 288 barras de 5 minutos.
SESSION_BARS = 288
BAR_SECONDS = 300
OPEN_MIN = 0            # 00:00 UTC
CLOSE_MIN = 1440        # 24:00 UTC
OR_MINUTES = 30         # rango de apertura por defecto
FLAT_BY_MIN = 1425      # 23:45 UTC


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(REPO, path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


scan = _load("trader-scanner/scan.py", "repo_scan")
tm = _load("trader-timemachine/timemachine.py", "repo_tm")
exitmod = _load("trader-exit/exit.py", "repo_exit")

# El motor del repo esta calibrado para la sesion NYSE; leomos sus constantes
# de sesion como variables de modulo y le damos las de cripto.
tm.SESSION_BARS = SESSION_BARS
tm.OPEN_MIN = OPEN_MIN
tm.CLOSE_MIN = CLOSE_MIN
tm.EARLY_MIN = CLOSE_MIN
tm.INTERVAL = BAR_SECONDS
tm.MIN_SESSIONS = 14


def _clock(minutes):
    return "%02d:%02d UTC" % divmod(minutes, 60)


tm.clock12 = _clock
tm.clock24 = _clock

import binance_feed as bf  # noqa: E402


class EngineError(Exception):
    pass


# ---------------------------------------------------------------- datos

def _bar_from_row(row):
    return {"t": int(row[0]) // 1000, "o": float(row[1]), "h": float(row[2]),
            "l": float(row[3]), "c": float(row[4]), "v": float(row[5])}


def sessions(symbol, days=60, interval="5m"):
    """Dias UTC completos como [(fecha, [barras])], del mas antiguo al mas nuevo."""
    rows = bf.klines_paged(symbol, interval, days=days)
    by_day = {}
    for row in rows:
        b = _bar_from_row(row)
        d = datetime.datetime.utcfromtimestamp(b["t"]).date()
        by_day.setdefault(d, {})[b["t"]] = b
    out = []
    for d in sorted(by_day):
        bars = [by_day[d][t] for t in sorted(by_day[d])]
        if len(bars) != SESSION_BARS:
            continue                      # dia incompleto: fuera, igual que el repo
        seq = []
        for i, b in enumerate(bars):
            seq.append({"date": d.isoformat(), "slot": i, "start": _clock(i * 5),
                        "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"],
                        "t": b["t"]})
        out.append((d.isoformat(), seq))
    return out


def today_bars(symbol, interval="5m"):
    """Barras del dia UTC en curso (puede estar incompleto)."""
    rows = bf.klines(symbol, interval, limit=SESSION_BARS)
    out = []
    for row in rows:
        b = _bar_from_row(row)
        d = datetime.datetime.utcfromtimestamp(b["t"]).date()
        if d != datetime.datetime.utcnow().date():
            continue
        out.append({"date": d.isoformat(), "slot": len(out), "start": _clock(len(out) * 5),
                    "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": b["v"], "t": b["t"]})
    return out


def daily_closes(symbol, days=180):
    """Cierres diarios (el mas viejo primero) para el escaner de setups."""
    rows = bf.klines_paged(symbol, "1d", days=days, limit=1000)
    return [float(r[4]) for r in rows]


def setups_for(symbol):
    """Setups del repo (breakout 20d, bull flag, reclaim MA20, oversold...) sobre el par."""
    closes = daily_closes(symbol)
    if len(closes) < 30:
        return [], {}
    tags, nums = scan.find_setups(closes)
    return tags, {k: (round(v, 4) if isinstance(v, float) else v) for k, v in nums.items()}


# ---------------------------------------------------------------- plan

def opening_range(day_bars, minutes=OR_MINUTES):
    n = max(1, minutes // 5)
    rows = day_bars[:n]
    return max(b["h"] for b in rows), min(b["l"] for b in rows)


def build_plan(symbol, date, entry_bar, entry, day_bars, or_minutes=OR_MINUTES,
               target_r=2.0, atr_n=14):
    """Arma el plan con la misma algebra de trader-exit (stop or-mid, objetivo 2R)."""
    or_high, or_low = opening_range(day_bars, or_minutes)
    if entry <= or_high:
        raise EngineError("la entrada %.2f no supera el maximo del rango %.2f" % (entry, or_high))
    try:
        # el repo multiplica por un Decimal: el objetivo 2R debe entrar como Decimal
        c = exitmod.compute(entry, "or_mid", None, "r", exitmod.D(target_r),
                            exitmod.D(or_high), exitmod.D(or_low))
    except Exception as e:
        raise EngineError("el calculo del plan fallo: %s" % e)
    atr = atr_n
    atr_val = None
    if atr_n:
        bars = day_bars[:entry_bar + 1]
        if len(bars) >= 3:
            atr_val, atr = exitmod.atr_of(bars, atr_n)
    plan = {
        "created_by": "crypto-exit", "symbol": symbol, "side": "buy", "date": date,
        "setup": "orb", "entry": round(float(c["entry"]), 2),
        "entry_time": _clock((entry_bar + 1) * 5), "entry_bar": entry_bar, "interval": "5m",
        "opening_range": {"high": round(float(or_high), 2), "low": round(float(or_low), 2),
                          "minutes": or_minutes},
        "stop": float(c["stop"]), "stop_rule": "or_mid", "stop_label": c["stop_label"],
        "target": float(c["target"]), "target_r": float(c["target_r"]),
        "target_label": c["target_label"], "risk_per_share": float(c["risk"]),
        "reward_risk": float(c["reward_risk"]), "flat_by": _clock(FLAT_BY_MIN),
        "stop_detail": c.get("stop_detail", ""),
        "created_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if atr_val is not None:
        plan["atr"] = round(float(atr_val), 4)
        plan["atr_bars"] = int(atr)
    return plan


def find_trigger(day_bars, or_minutes=OR_MINUTES, from_bar=None, to_bar=None):
    """Primer giro que cierra por encima del maximo del rango de apertura."""
    n = max(1, or_minutes // 5)
    or_high, or_low = opening_range(day_bars, or_minutes)
    start = n if from_bar is None else max(n, from_bar)
    end = len(day_bars) - 1 if to_bar is None else min(to_bar, len(day_bars) - 1)
    for i in range(start, end + 1):
        if day_bars[i]["c"] > or_high:
            return {"bar": i, "price": day_bars[i]["c"], "or_high": or_high, "or_low": or_low}
    return None


# ---------------------------------------------------------------- time machine

def time_machine(symbol, plan, sess, replays=10000, seed=19, window=2, entry_bars=None):
    """El Time Machine del repo, corrido sobre dias UTC completos de cripto.

    El pool son las sesiones completas ANTERIORES al dia del plan (igual que el
    repo, que excluye el dia de la entrada); el dia de la entrada puede estar
    incompleto si es el dia en curso."""
    days = {d: {b["slot"]: b for b in bars} for d, bars in sess}
    if entry_bars:
        days[plan["date"]] = {b["slot"]: b for b in entry_bars}
    pool_sessions = [(d, bars) for d, bars in sess if d < plan["date"]]
    entry_day = days.get(plan["date"], {})
    k = plan["entry_bar"]
    if k not in entry_day:
        raise EngineError("no hay barra de entrada para %s en %s" % (symbol, plan["date"]))
    if len(pool_sessions) < cc_min_sessions():
        raise EngineError("solo %d dias completos antes de %s (se necesitan %d)"
                          % (len(pool_sessions), plan["date"], cc_min_sessions()))
    pool = tm.build_pool(pool_sessions)
    last = SESSION_BARS - 1
    mc = tm.simulate(pool, plan["entry"], plan["stop"], plan["target"], k, last,
                     replays, seed, window, plan["side"])
    mc["until"] = _clock(FLAT_BY_MIN)
    mc["pool_sessions"] = len(pool_sessions)
    mc["pool_from"] = pool_sessions[0][0]
    mc["pool_to"] = pool_sessions[-1][0]
    rule = tm.resolve_rule(plan, entry_day)
    history = tm.history_replay(pool_sessions, rule, last, plan["side"]) if rule else {
        "sessions": len(pool_sessions), "triggered": 0, "rule": None, "trades": [],
        "note": "sin regla que reproducir"}
    return {
        "created_by": "crypto-timemachine",
        "data": {"symbol": symbol, "interval": "5m", "range": "%d dias UTC" % len(pool_sessions),
                 "sessions": len(pool_sessions), "pool_from": pool_sessions[0][0],
                 "pool_to": pool_sessions[-1][0]},
        "plan": plan,
        "mc": mc,
        "history": history,
        "verdict": tm.verdict(mc),
        "verdict_notes": tm.verdict_notes(mc),
        "note": "Simulacion construida con las barras propias del par. No es una prediccion.",
    }


def cc_min_sessions():
    return tm.MIN_SESSIONS


# ---------------------------------------------------------------- riesgo y tamano

DEFAULT_CONFIG = {
    "budget_usdt": 500.0,
    "cash_buffer_pct": 20,
    "max_position_pct": 50,
    "max_order_usdt": 200.0,
    "min_order_usdt": 10.0,
    "max_loss_per_trade_usdt": 15.0,
    "max_daily_loss_usdt": 40.0,
    "max_trades_per_day": 2,
    "min_reward_risk": 1.5,
    "require_stop": True,
    "flat_by": "23:45",
    "paper": True,
    "blocked": [],
}


def load_config(path=None):
    path = path or os.path.join(STATE_DIR, "config.json")
    cfg = dict(DEFAULT_CONFIG)
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                doc = json.load(fh)
            for k in DEFAULT_CONFIG:
                if doc.get(k) is not None:
                    cfg[k] = doc[k]
        except (OSError, ValueError):
            pass
    return cfg


def size_position(plan, cfg, filters):
    """Tamano por perdida maxima, redondeado al stepSize del par."""
    risk = plan["entry"] - plan["stop"]
    if risk <= 0:
        raise EngineError("riesgo no positivo")
    qty = cfg["max_loss_per_trade_usdt"] / risk
    step = filters.get("step_size") or 0.00001
    qty = (qty // step) * step
    notional = qty * plan["entry"]
    if notional > cfg["max_order_usdt"]:
        qty = (cfg["max_order_usdt"] / plan["entry"] // step) * step
        notional = qty * plan["entry"]
    cap = cfg["budget_usdt"] * cfg["max_position_pct"] / 100.0
    if notional > cap:
        qty = (cap / plan["entry"] // step) * step
        notional = qty * plan["entry"]
    max_loss = qty * risk
    return {"qty": round(qty, 8), "notional": round(notional, 2),
            "max_loss_usdt": round(max_loss, 2), "risk_per_unit": round(risk, 2),
            "step_size": step}


def risk_check(order, plan, cfg, portfolio, ledger_today, filters):
    """Reglas de riesgo propias de cripto, con el mismo vocabulario del repo."""
    reasons, warns, info = [], [], []
    sym = order.get("symbol")
    if not sym:
        reasons.append("formato: sin simbolo")
    if order.get("side") != "buy":
        reasons.append("formato: solo largos en esta version")
    qty = float(order.get("qty") or 0)
    if qty <= 0:
        reasons.append("formato: cantidad invalida")
    if sym in (cfg.get("blocked") or []):
        reasons.append("bloqueado: %s esta en la lista de bloqueo" % sym)
    notional = qty * plan["entry"]
    if notional < cfg["min_order_usdt"]:
        reasons.append("tamano: %.2f USDT esta bajo el minimo de %.2f" % (notional, cfg["min_order_usdt"]))
    if notional > cfg["max_order_usdt"]:
        reasons.append("tamano: %.2f USDT esta sobre el maximo de %.2f" % (notional, cfg["max_order_usdt"]))
    if notional > cfg["budget_usdt"] * cfg["max_position_pct"] / 100.0:
        reasons.append("posicion: %.2f USDT esta sobre el %.0f%% del presupuesto"
                       % (notional, cfg["max_position_pct"]))
    if notional > portfolio.get("cash", 0):
        reasons.append("efectivo: %.2f USDT de compra contra %.2f USDT disponibles"
                       % (notional, portfolio.get("cash", 0)))
    if notional > cfg["budget_usdt"]:
        reasons.append("presupuesto: %.2f USDT esta sobre el presupuesto de %.2f"
                       % (notional, cfg["budget_usdt"]))
    if cfg.get("require_stop") and not plan.get("stop"):
        reasons.append("stop: el plan no trae stop")
    if plan.get("stop") and plan["stop"] >= plan["entry"]:
        reasons.append("stop: el stop no esta bajo la entrada")
    if plan.get("reward_risk", 0) < cfg["min_reward_risk"]:
        reasons.append("riesgo/beneficio: %.2f esta bajo el minimo de %.2f"
                       % (plan["reward_risk"], cfg["min_reward_risk"]))
    max_loss = qty * (plan["entry"] - plan["stop"])
    if max_loss > cfg["max_loss_per_trade_usdt"] + 1e-6:
        reasons.append("perdida: %.2f USDT en el stop esta sobre el maximo de %.2f"
                       % (max_loss, cfg["max_loss_per_trade_usdt"]))
    day_loss = ledger_today.get("max_loss_sum", 0.0) + max_loss
    if day_loss > cfg["max_daily_loss_usdt"] + 1e-6:
        reasons.append("perdida diaria: %.2f USDT con esta operacion esta sobre el maximo de %.2f"
                       % (day_loss, cfg["max_daily_loss_usdt"]))
    if ledger_today.get("trades", 0) >= cfg["max_trades_per_day"]:
        reasons.append("limite diario: ya hubo %d operaciones hoy" % ledger_today.get("trades", 0))
    # duplicado: el repo bloquea el mismo simbolo y lado en el mismo lote o ya colocado
    held_qty = 0.0
    for p in portfolio.get("positions", []):
        if str(p.get("symbol", "")).upper() == str(sym).upper():
            held_qty += float(p.get("qty") or 0)
    if held_qty > 1e-9:
        reasons.append("duplicado: ya hay %.8f %s en cartera, no se suma otra posicion"
                       % (held_qty, sym))
    if filters.get("min_notional") and notional < filters["min_notional"]:
        reasons.append("formato: Binance exige %.2f USDT minimo para %s"
                       % (filters["min_notional"], sym))
    if not cfg.get("paper", True):
        warns.append("CUENTA REAL: estas ordenes mueven dinero de verdad")
    else:
        info.append("Papel: la orden se simula, no toca la cuenta de Binance")
    return {"verdict": "PASS" if not reasons else "BLOCK", "reasons": reasons,
            "warnings": warns, "info": info, "max_loss_usdt": round(max_loss, 2),
            "notional": round(notional, 2)}


# ---------------------------------------------------------------- papelera

def _ledger_path():
    return os.path.join(STATE_DIR, "ledger.json")


def load_ledger():
    path = _ledger_path()
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    return {"cash": DEFAULT_CONFIG["budget_usdt"], "positions": [], "trades": [],
            "equity_curve": [], "realized_pnl": 0.0, "created_at": datetime.datetime.utcnow().isoformat()}


def save_ledger(led):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = _ledger_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(led, fh, indent=2)
    os.replace(tmp, _ledger_path())


def today_summary(led, day=None):
    day = day or datetime.datetime.utcnow().date().isoformat()
    trades = [t for t in led.get("trades", []) if t.get("date") == day]
    return {"date": day, "trades": len(trades),
            "max_loss_sum": sum(abs(t.get("max_loss_usdt", 0)) for t in trades),
            "realized": sum(t.get("pnl_usdt", 0) for t in trades)}


def portfolio_view(led, prices):
    """Efectivo + posiciones valoradas a precio de mercado."""
    cash = led.get("cash", 0.0)
    pos = []
    for p in led.get("positions", []):
        px = prices.get(p["symbol"])
        value = px * p["qty"] if px else p["cost_usdt"]
        pos.append({"symbol": p["symbol"], "qty": p["qty"], "entry": p["entry"],
                    "stop": p.get("stop"), "target": p.get("target"),
                    "cost_usdt": p["cost_usdt"], "value_usdt": round(value, 2),
                    "unrealized_usdt": round(value - p["cost_usdt"], 2),
                    "price": px, "opened": p.get("opened"), "max_loss_usdt": p.get("max_loss_usdt")})
    equity = cash + sum(p["value_usdt"] for p in pos)
    return {"cash": round(cash, 2), "positions": pos, "equity_usdt": round(equity, 2),
            "realized_pnl": round(led.get("realized_pnl", 0.0), 2),
            "start_equity": led.get("start_equity", led.get("cash", 0.0))}
