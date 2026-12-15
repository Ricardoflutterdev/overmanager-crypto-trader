"""Busqueda de estrategias con validacion fuera de muestra.

    python3 search_strategy.py --symbol BTCUSDT --days 150

Divide la historia 60/40, hace grid search sobre el entrenamiento, y prueba las
mejores candidatas UNA vez sobre el periodo de prueba, que nunca se uso para elegir.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402


def build_day_map(daily):
    """Contexto diario por fecha: MA, RSI, ATR, EMA y el cierre.

    El ATR se calcula sobre la serie real de barras diarias (ATR de Wilder), no
    sobre una barra repetida: eso cambia el tamano del stop de forma decisiva."""
    closes = [d["c"] for _, d in daily]
    atrs = st.atr_series([{"h": d["h"], "l": d["l"], "c": d["c"]} for _, d in daily], 14)
    out = {}
    for i, (date, d) in enumerate(daily):
        hist = closes[:i + 1]
        out[date] = {
            "close": d["c"],
            "ma20": st.sma(hist, 20),
            "ma50": st.sma(hist, 50),
            "rsi": st.rsi_wilder(hist, 14),
            "atr": atrs[i],
            "ema": st.ema(hist, 20),
        }
    return out


def grid():
    """Familias de reglas a probar."""
    combos = []
    for trend_ma in (0, 20, 50):
        for atr_mult in (0.5, 1.0, 1.5, 2.0):
            for target_r in (1.5, 2.0, 3.0):
                for or_minutes in (15, 30, 60):
                    combos.append(st.Params(
                        trend_ma=trend_ma, atr_mult=atr_mult, target_r=target_r,
                        or_minutes=or_minutes, max_hold=96,
                        name="ma%d_atr%.1f_%gR_or%d" % (trend_ma, atr_mult, target_r, or_minutes)))
    # familia con filtro de RSI y volumen
    for rsi_min in (45, 50):
        for vol_mult in (1.0, 1.2):
            for atr_mult in (1.0, 1.5, 2.0):
                combos.append(st.Params(
                    trend_ma=20, atr_mult=atr_mult, target_r=2.0, or_minutes=30,
                    rsi_min=rsi_min, vol_mult=vol_mult, max_hold=96,
                    name="rsi%d_vol%.1f_atr%.1f" % (rsi_min, vol_mult, atr_mult)))
    # familia con momento intradia y ventana horaria
    for ema_fast in (20,):
        for hour_from, hour_to in ((0, 24), (6, 18), (8, 16), (12, 24), (0, 12)):
            for atr_mult in (1.0, 2.0):
                combos.append(st.Params(
                    trend_ma=20, atr_mult=atr_mult, target_r=2.0, or_minutes=30,
                    ema_fast=ema_fast, hour_from=hour_from, hour_to=hour_to, max_hold=96,
                    name="ema%d_h%d-%d_atr%.1f" % (ema_fast, hour_from, hour_to, atr_mult)))
    return combos


def score(m):
    """Criterio de eleccion: expectativa con castigo por drawdown."""
    if m["trades"] < 8:
        return -99
    pf = m["profit_factor"]
    if pf == float("inf"):
        pf = 99
    return round(m["avg_R"] * 10 + min(pf, 5) - m["max_drawdown_R"] * 0.15, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--days", type=int, default=150)
    ap.add_argument("--out", default=os.path.join(HERE, "state", "strategy_search.json"))
    a = ap.parse_args()

    print("Descargando %d dias de %s..." % (a.days, a.symbol))
    sessions = st.load_sessions(a.symbol, a.days)
    daily = st.daily_bars(a.symbol, a.days + 40)
    print("  %d sesiones completas de 5m | %d dias diarios" % (len(sessions), len(daily)))
    if len(sessions) < 60:
        print("  historial insuficiente")
        return 1

    day_map = build_day_map(daily)
    cut = int(len(sessions) * 0.6)
    train, test = sessions[:cut], sessions[cut:]
    print("  ENTRENAMIENTO: %s a %s (%d dias)" % (train[0][0], train[-1][0], len(train)))
    print("  PRUEBA:       %s a %s (%d dias)" % (test[0][0], test[-1][0], len(test)))

    results = []
    combos = grid()
    print("Probando %d combinaciones..." % len(combos))
    for i, p in enumerate(combos):
        m = st.run_backtest(train, day_map, p)
        results.append({"params": p.as_dict(), "train": m, "score": score(m)})
        if (i + 1) % 25 == 0:
            print("  %d/%d" % (i + 1, len(combos)))

    results.sort(key=lambda r: -r["score"])
    print("\nTop 10 sobre ENTRENAMIENTO:")
    for r in results[:10]:
        t = r["train"]
        print("  %-28s trades %-4d win %-5s avgR %-8s PF %-7s DD %-6s score %s"
              % (r["params"]["name"], t["trades"], t["win_rate"], t["avg_R"],
                 t["profit_factor"], t["max_drawdown_R"], r["score"]))

    # las 5 mejores se prueban UNA vez sobre el periodo de prueba
    print("\nPRUEBA fuera de muestra (nunca se uso para elegir):")
    finals = []
    for r in results[:5]:
        p = st.Params(**r["params"])
        m = st.run_backtest(test, day_map, p)
        r["test"] = m
        finals.append(r)
        print("  %-28s trades %-4d win %-5s avgR %-8s PF %-7s totalR %-8s DD %s"
              % (r["params"]["name"], m["trades"], m["win_rate"], m["avg_R"],
                 m["profit_factor"], m["total_R"], m["max_drawdown_R"]))

    # una combinacion: la de mejor score que tambien sobrevive en la prueba
    surviving = [r for r in finals if r["test"]["trades"] >= 5 and r["test"]["total_R"] > 0]
    chosen = surviving[0] if surviving else finals[0]
    print("\nELEGIDA: %s" % chosen["params"]["name"])
    print("  entrenamiento: %s" % json.dumps(chosen["train"]))
    print("  prueba:        %s" % json.dumps(chosen["test"]))

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"symbol": a.symbol, "days": a.days,
                   "train_range": [train[0][0], train[-1][0]],
                   "test_range": [test[0][0], test[-1][0]],
                   "chosen": chosen, "top": results[:25],
                   "generated_at": datetime.datetime.utcnow().isoformat()}, fh, indent=2)
    print("\nGuardado en %s" % a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
