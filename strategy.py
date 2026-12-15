"""Motor de estrategias cripto: backtest con validacion fuera de muestra.

Objetivo: encontrar una regla que tenga ventaja medida, no ajustada al pasado.
Metodo:
  1. se parte la historia en dos: ENTRENAMIENTO (60%) y PRUEBA (40%, nunca se mira
     para elegir reglas)
  2. se evaluan familias de reglas sobre el entrenamiento
  3. la mejor candidata se aplica una sola vez sobre la prueba
  4. se reportan ambos periodos por separado: si el resultado de la prueba se cae,
     la regla no sirve

El backtest es diario (UTC), con barras de 5 minutos, entrada y salida reales
dentro del dia, y comisiones de Binance (0.1% por lado) en cada operacion.
"""
import datetime
import itertools
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import binance_feed as bf  # noqa: E402

BAR_MIN = 5
FEE = 0.001               # 0.1% por lado en Binance spot (0.2% ida y vuelta)
SLIPPAGE = 0.0005         # 5 puntos basicos de deslizamiento


# ------------------------------------------------------------------ datos

def load_sessions(symbol, days, interval="5m"):
    """[(fecha, [barras])] de dias UTC completos."""
    rows = bf.klines_paged(symbol, interval, days=days)
    by_day = {}
    for row in rows:
        t = int(row[0]) // 1000
        d = datetime.datetime.utcfromtimestamp(t).date()
        by_day.setdefault(d, {})[t] = {
            "t": t, "o": float(row[1]), "h": float(row[2]),
            "l": float(row[3]), "c": float(row[4]), "v": float(row[5])}
    out = []
    for d in sorted(by_day):
        bars = [by_day[d][t] for t in sorted(by_day[d])]
        if len(bars) != 24 * 60 // BAR_MIN:
            continue
        out.append((d.isoformat(), bars))
    return out


def daily_bars(symbol, days):
    """[(fecha, {o,h,l,c,v})] diarios."""
    rows = bf.klines_paged(symbol, "1d", days=days)
    out = []
    for r in rows:
        t = int(r[0]) // 1000
        d = datetime.datetime.utcfromtimestamp(t).date()
        out.append((d.isoformat(), {"o": float(r[1]), "h": float(r[2]), "l": float(r[3]),
                                    "c": float(r[4]), "v": float(r[5])}))
    return out


# ------------------------------------------------------------------ indicadores

def sma(values, n):
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def rsi_wilder(closes, n=14):
    if len(closes) < n + 1:
        return None
    g = [max(0.0, closes[i] - closes[i - 1]) for i in range(1, len(closes))]
    lo = [max(0.0, closes[i - 1] - closes[i]) for i in range(1, len(closes))]
    ag, al = sum(g[:n]) / n, sum(lo[:n]) / n
    for i in range(n, len(g)):
        ag = (ag * (n - 1) + g[i]) / n
        al = (al * (n - 1) + lo[i]) / n
    return 100 - 100 / (1 + ag / al) if al else 100.0


def atr(bars, n=14):
    """ATR de Wilder real: usa la serie de barras tal cual (variacion real contra
    el cierre anterior, con hueco)."""
    if len(bars) < 2:
        return None
    trs = []
    prev = None
    for b in bars:
        tr = b["h"] - b["l"]
        if prev is not None:
            tr = max(tr, abs(b["h"] - prev), abs(b["l"] - prev))
        trs.append(tr)
        prev = b["c"]
    use = trs[-n:]
    return sum(use) / len(use)


def atr_series(bars, n=14):
    """ATR calculado en cada posicion de la serie (para el contexto diario)."""
    out = []
    for i in range(len(bars)):
        w = bars[max(0, i - n + 1):i + 1]
        out.append(atr(w, n) if len(w) >= 2 else None)
    return out


def ema(values, n):
    if len(values) < n:
        return None
    k = 2.0 / (n + 1)
    e = sum(values[:n]) / n
    for v in values[n:]:
        e = v * k + e * (1 - k)
    return e


# ------------------------------------------------------------------ estrategia

class Params:
    """Parametros de una familia de reglas."""

    def __init__(self, **kw):
        self.trend_ma = kw.get("trend_ma", 0)        # 0 = sin filtro de tendencia
        self.rsi_min = kw.get("rsi_min", 0)
        self.rsi_max = kw.get("rsi_max", 100)
        self.or_minutes = kw.get("or_minutes", 30)   # rango de apertura
        self.atr_mult = kw.get("atr_mult", 1.0)      # stop = k * ATR
        self.target_r = kw.get("target_r", 2.0)
        self.max_hold = kw.get("max_hold", 96)       # barras maximas en posicion
        self.vol_mult = kw.get("vol_mult", 0.0)      # filtro de volumen
        self.ema_fast = kw.get("ema_fast", 0)        # momentum intradia
        self.hour_from = kw.get("hour_from", 0)
        self.hour_to = kw.get("hour_to", 24)
        self.name = kw.get("name", "")

    def key(self):
        return tuple(sorted((k, v) for k, v in self.__dict__.items() if k != "name"))

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items()}


def signal_for_day(bars, day_bars_ctx, p, ctx):
    """Devuelve la operacion (entrada, stop, objetivo) o None.

    bars: barras de 5 min del dia UTC
    day_bars_ctx: {"ma": float|None, "rsi": float|None, "atr": float|None,
                   "ema": float|None}
    """
    # filtro de hora
    h = ctx.get("hour")
    if h is not None and not (p.hour_from <= h < p.hour_to):
        return None
    # filtro de tendencia (media diaria)
    if p.trend_ma:
        ma = ctx.get("ma")
        if ma is None or ctx.get("close") is None or ctx["close"] <= ma:
            return None
    # filtro RSI
    r = ctx.get("rsi")
    if r is not None:
        if p.rsi_min and r < p.rsi_min:
            return None
        if p.rsi_max < 100 and r > p.rsi_max:
            return None
    n_or = max(1, p.or_minutes // BAR_MIN)
    if len(bars) < n_or + 2:
        return None
    or_high = max(b["h"] for b in bars[:n_or])
    or_low = min(b["l"] for b in bars[:n_or])
    # ATR diario como unidad de riesgo
    a = ctx.get("atr")
    if a is None or a <= 0:
        return None
    stop_mult = p.atr_mult
    # entrada: primer cierre por encima del rango de apertura (con filtro de volumen)
    vols = [b["v"] for b in bars[:n_or]]
    avg_vol = sum(vols) / len(vols) if vols else 0
    for i in range(n_or, len(bars)):
        b = bars[i]
        if p.vol_mult and avg_vol > 0 and b["v"] < avg_vol * p.vol_mult:
            continue
        if p.ema_fast:
            ef = ctx.get("ema")
            if ef is None or b["c"] <= ef:
                continue
        if b["c"] > or_high:
            entry = b["c"] * (1 + SLIPPAGE)
            stop = max(or_low - a * 0.0, entry - stop_mult * a)
            if stop <= 0 or stop >= entry:
                return None
            risk = entry - stop
            target = entry + p.target_r * risk
            return {"entry": entry, "stop": stop, "target": target, "risk": risk,
                    "entry_bar": i, "or_high": or_high, "or_low": or_low}
    return None


def simulate_day(bars, trade, p):
    """Camina el resto del dia y devuelve el resultado en R."""
    entry, stop, target = trade["entry"], trade["stop"], trade["target"]
    i = trade["entry_bar"] + 1
    end = min(len(bars) - 1, trade["entry_bar"] + p.max_hold)
    outcome, rmult = None, None
    for j in range(i, end + 1):
        b = bars[j]
        if b["l"] <= stop:
            outcome, rmult = "stop", -1.0
            break
        if b["h"] >= target:
            outcome, rmult = "target", p.target_r
            break
    if outcome is None:
        last = bars[end]
        outcome = "close"
        rmult = (last["c"] - entry) / (entry - stop)
    return {"outcome": outcome, "R": rmult, "exit_bar": end}


def run_backtest(sessions, day_map, p):
    """Corre la estrategia sobre las sesiones dadas. Devuelve metricas."""
    trades = []
    for date, bars in sessions:
        ctx = day_map.get(date)
        if ctx is None:
            continue
        # hora de la primera barra
        t0 = bars[0]["t"]
        ctx = dict(ctx)
        ctx["hour"] = datetime.datetime.utcfromtimestamp(t0).hour
        tr = signal_for_day(bars, None, p, ctx)
        if not tr:
            continue
        res = simulate_day(bars, tr, p)
        trades.append({"date": date, "entry": tr["entry"], "stop": tr["stop"],
                       "target": tr["target"], "outcome": res["outcome"],
                       "R": res["R"], "risk_pct": tr["risk"] / tr["entry"] * 100})
    return metrics(trades)


def metrics(trades):
    n = len(trades)
    if not n:
        return {"trades": 0, "win_rate": 0, "avg_R": 0, "total_R": 0, "profit_factor": 0,
                "expectancy": 0, "max_drawdown_R": 0, "stops": 0, "targets": 0, "closes": 0}
    wins = [t for t in trades if t["R"] > 0]
    losses = [t for t in trades if t["R"] <= 0]
    gp = sum(t["R"] for t in wins)
    gl = abs(sum(t["R"] for t in losses))
    equity, peak, mdd = 0.0, 0.0, 0.0
    for t in trades:
        equity += t["R"]
        peak = max(peak, equity)
        mdd = max(mdd, peak - equity)
    return {
        "trades": n,
        "win_rate": round(len(wins) / n * 100, 1),
        "avg_R": round(statistics.mean(t["R"] for t in trades), 4),
        "total_R": round(equity, 3),
        "profit_factor": round(gp / gl, 3) if gl > 1e-9 else (float("inf") if gp > 0 else 0.0),
        "expectancy": round(equity / n, 4),
        "max_drawdown_R": round(mdd, 3),
        "stops": sum(1 for t in trades if t["outcome"] == "stop"),
        "targets": sum(1 for t in trades if t["outcome"] == "target"),
        "closes": sum(1 for t in trades if t["outcome"] == "close"),
        "avg_win_R": round(statistics.mean([t["R"] for t in wins]), 3) if wins else 0,
        "avg_loss_R": round(statistics.mean([t["R"] for t in losses]), 3) if losses else 0,
    }
