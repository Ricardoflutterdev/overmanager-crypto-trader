"""Busqueda amplia de estrategias, con el coste real de comisiones por tamano de cuenta.

El hallazgo que cambia el diseno: con 10 USD, cada ida y vuelta a Binance cuesta
0.2% del capital (0.1% por lado). Si el riesgo por operacion es del 1%, ese fee es
0.2R: la estrategia tiene que ganar mas de 0.2R neto por trade solo para no perder.
Este modulo mide el PnL NETO con fees, no el R bruto.

Familias probadas:
  A. Ruptura del rango de apertura (la del pack original), con filtros
  B. Reversion a la media: bandas de Bollinger
  C. Momentum con confirmacion de volumen
  D. Ventana horaria (el mismo trade todos los dias a cierta hora)
  E. Cruce de medias intradia
"""
import datetime
import json
import math
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402

BAR_MIN = 5


def net_r(trade_r, entry, risk, fee, equity):
    """Convierte R bruto en R neto: el fee se paga sobre el notional, no sobre el riesgo."""
    notional = entry * (equity / max(equity, 1.0))  # no se usa; se calcula abajo
    return trade_r


def apply_costs(trades, equity, fee=st.FEE, risk_pct=0.01):
    """Convierte la lista de trades en PnL neto con comisiones.

    - el riesgo por trade es risk_pct del capital (posicion Dimensionada)
    - la comision es fee por lado sobre el notional arriesgado
    - el fee en R = (fee * 2) / risk_pct   (ida y vuelta sobre el notional)
    """
    out = []
    for t in trades:
        r_gross = t["R"]
        fee_r = (fee * 2.0) / max(risk_pct, 1e-6)
        out.append({**t, "R_gross": r_gross, "fee_R": round(fee_r, 4),
                    "R_net": round(r_gross - fee_r, 4)})
    return out


def pnl_from_trades(trades, equity0, risk_pct=0.01, fee=st.FEE):
    """PnL en dinero: posicion Dimensionada por riesgo, fees incluidos."""
    equity = equity0
    curve = []
    for t in trades:
        risk_usd = equity * risk_pct
        gross_usd = t["R"] * risk_usd
        # el fee se paga sobre el notional ~= riesgo / (entry-stop)/entry
        rpct = t.get("risk_pct") or risk_pct * 100
        notional = risk_usd / max(rpct / 100.0, 1e-6)
        fee_usd = notional * fee * 2.0
        net = gross_usd - fee_usd
        equity += net
        curve.append({"date": t["date"], "equity": round(equity, 4),
                      "net_usd": round(net, 4), "r_gross": t["R"]})
    return {"start": equity0, "end": round(equity, 4),
            "return_pct": round((equity / equity0 - 1) * 100, 3),
            "curve": curve}


def max_dd_usd(curve):
    peak, mdd = None, 0.0
    for p in curve:
        e = p["equity"]
        peak = e if peak is None else max(peak, e)
        mdd = max(mdd, peak - e)
    return round(mdd, 4)


# ------------------------------------------------------------------ familia B: Bollinger

def bollinger(bars, n=20, k=2.0):
    """(media, banda superior, banda inferior) en la barra i, usando las n barras previas."""
    out = []
    for i in range(len(bars)):
        if i < n:
            out.append(None)
            continue
        w = [b["c"] for b in bars[i - n:i]]
        m = sum(w) / n
        sd = math.sqrt(sum((x - m) ** 2 for x in w) / n)
        out.append((m, m + k * sd, m - k * sd))
    return out


def family_bollinger(sessions, day_map, n=20, k=2.0, exit_r=2.0, max_hold=48,
                     trend_ma=0, side="long"):
    trades = []
    for date, bars in sessions:
        ctx = day_map.get(date)
        if ctx is None:
            continue
        if trend_ma:
            ma = ctx.get("ma20")
            if ma is None or ctx["close"] <= ma:
                continue
        bands = bollinger(bars, n, k)
        for i in range(n + 1, len(bars)):
            b = bands[i]
            if b is None:
                continue
            mid, up, low = b
            entry = None
            if side == "long" and bars[i]["c"] < low:
                entry = bars[i]["c"]
            elif side == "short" and bars[i]["c"] > up:
                entry = bars[i]["c"]
            if entry is None:
                continue
            risk = ctx.get("atr")
            if not risk:
                break
            stop = entry - risk if side == "long" else entry + risk
            target = entry + exit_r * abs(entry - stop) if side == "long" else entry - exit_r * abs(entry - stop)
            end = min(len(bars) - 1, i + max_hold)
            outcome, R = None, None
            for j in range(i + 1, end + 1):
                bj = bars[j]
                if side == "long":
                    if bj["l"] <= stop:
                        outcome, R = "stop", -1.0
                        break
                    if bj["h"] >= target:
                        outcome, R = "target", exit_r
                        break
                else:
                    if bj["h"] >= stop:
                        outcome, R = "stop", -1.0
                        break
                    if bj["l"] <= target:
                        outcome, R = "target", exit_r
                        break
            if outcome is None:
                cl = bars[end]["c"]
                outcome = "close"
                R = ((cl - entry) if side == "long" else (entry - cl)) / abs(entry - stop)
            trades.append({"date": date, "entry": entry, "stop": stop, "target": target,
                           "outcome": outcome, "R": R,
                           "risk_pct": abs(entry - stop) / entry * 100})
            break
    return trades


# ------------------------------------------------------------------ familia E: cruce de medias

def family_ema_cross(sessions, day_map, fast=9, slow=21, exit_r=2.0, max_hold=96,
                     trend_ma=0, rsi_max=100):
    trades = []
    for date, bars in sessions:
        ctx = day_map.get(date)
        if ctx is None:
            continue
        if trend_ma:
            ma = ctx.get("ma20")
            if ma is None or ctx["close"] <= ma:
                continue
        closes = [b["c"] for b in bars]
        if len(closes) < slow + 2:
            continue
        ef = st.ema(closes[:slow], fast)
        es = st.ema(closes[:slow], slow)
        if ef is None or es is None:
            continue
        for i in range(slow + 1, len(bars)):
            ef2 = st.ema(closes[:i], fast)
            es2 = st.ema(closes[:i], slow)
            if ef2 is None or es2 is None:
                break
            if ef > es and ef2 <= es2:
                continue
            if ef <= es and ef2 > es2:
                entry = bars[i]["c"]
                risk = ctx.get("atr")
                if not risk:
                    break
                stop = entry - risk
                target = entry + exit_r * risk
                end = min(len(bars) - 1, i + max_hold)
                outcome, R = None, None
                for j in range(i + 1, end + 1):
                    bj = bars[j]
                    if bj["l"] <= stop:
                        outcome, R = "stop", -1.0
                        break
                    if bj["h"] >= target:
                        outcome, R = "target", exit_r
                        break
                if outcome is None:
                    cl = bars[end]["c"]
                    outcome = "close"
                    R = (cl - entry) / risk
                trades.append({"date": date, "entry": entry, "stop": stop, "target": target,
                               "outcome": outcome, "R": R,
                               "risk_pct": risk / entry * 100})
                break
    return trades


# ------------------------------------------------------------------ familia D: solo hora

def family_hour(sessions, day_map, hour=12, exit_r=2.0, max_hold=48, atr_mult=1.0):
    """Todos los dias, una entrada a una hora fija."""
    trades = []
    for date, bars in sessions:
        ctx = day_map.get(date)
        if ctx is None:
            continue
        risk = ctx.get("atr")
        if not risk:
            continue
        target_bar = hour * (60 // BAR_MIN)
        if target_bar >= len(bars) - 2:
            continue
        entry = bars[target_bar]["c"]
        stop = entry - atr_mult * risk
        if stop <= 0:
            continue
        target = entry + exit_r * atr_mult * risk
        end = min(len(bars) - 1, target_bar + max_hold)
        outcome, R = None, None
        for j in range(target_bar + 1, end + 1):
            bj = bars[j]
            if bj["l"] <= stop:
                outcome, R = "stop", -1.0
                break
            if bj["h"] >= target:
                outcome, R = "target", exit_r
                break
        if outcome is None:
            cl = bars[end]["c"]
            outcome = "close"
            R = (cl - entry) / (entry - stop)
        trades.append({"date": date, "entry": entry, "stop": stop, "target": target,
                       "outcome": outcome, "R": R, "risk_pct": (entry - stop) / entry * 100})
    return trades


# ------------------------------------------------------------------ evaluacion

def evaluate(trades, equity0=10.0, risk_pct=0.01, fee=st.FEE):
    """Metricas con dinero real y fees."""
    if not trades:
        return {"trades": 0, "win_rate": 0, "avg_R_net": 0, "profit_factor": 0,
                "return_pct": 0, "end_equity": equity0, "max_dd_usd": 0,
                "fees_usd": 0, "sharpe_like": 0}
    pnl = pnl_from_trades(trades, equity0, risk_pct, fee)
    curve = pnl["curve"]
    nets = [c["net_usd"] for c in curve]
    wins = [x for x in nets if x > 0]
    losses = [x for x in nets if x <= 0]
    gp = sum(wins)
    gl = abs(sum(losses))
    fees = 0.0
    for t in trades:
        rpct = t.get("risk_pct") or risk_pct * 100
        notional = (pnl["start"] * risk_pct) / max(rpct / 100.0, 1e-6)
        fees += notional * fee * 2.0
    sd = statistics.pstdev(nets) if len(nets) > 1 else 0.0
    return {
        "trades": len(trades),
        "win_rate": round(len(wins) / len(nets) * 100, 1),
        "avg_R_net": round(statistics.mean(t.get("R_net", 0) for t in
                                           apply_costs(trades, equity0, fee, risk_pct)), 4),
        "avg_usd": round(statistics.mean(nets), 4),
        "profit_factor": round(gp / gl, 3) if gl > 1e-9 else (float("inf") if gp > 0 else 0.0),
        "return_pct": pnl["return_pct"],
        "end_equity": pnl["end"],
        "max_dd_usd": max_dd_usd(curve),
        "fees_usd": round(fees, 4),
        "sd_usd": round(sd, 4),
    }
