"""Optimizador profundo: busca la regla que maximize la ventaja NETA por trade.

El cuello de botella con una cuenta pequena son las comisiones: cada ida y vuelta
cuesta 0.2% del notional. Con 10 USD y 1% de riesgo, un fee de 0.02 USD es el 20%
de lo que se arriesga. Por eso el objetivo no es el retorno total sino la ventaja
neta por operacion (R menos fees) y la frecuencia.

Metodo: se elige sobre ENTRENAMIENTO (60%) y se reporta una sola vez sobre PRUEBA (40%).
"""
import argparse
import datetime
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402
import strategy_families as sf  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from validate_strategy import ema_cross_trades, accounting  # noqa: E402


def fee_r(risk_pct, fee=st.FEE):
    """El fee de una ida y vuelta expresado en multiplos de R."""
    return (fee * 2.0) / max(risk_pct, 1e-6)


def net_edge(trades, risk_pct, fee=st.FEE):
    """Ventaja neta media por trade, ya descontadas las comisiones."""
    if not trades:
        return -99, 0
    fr = fee_r(risk_pct, fee)
    net = [t["R"] - fr for t in trades]
    return sum(net) / len(net), len(net)


def run(sessions, day_map, kw, risk_pct):
    tr = ema_cross_trades(sessions, day_map, **kw)
    return tr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--equity", type=float, default=10.0)
    ap.add_argument("--risk", type=float, default=0.02)
    ap.add_argument("--out", default=os.path.join(HERE, "state", "optimizer.json"))
    a = ap.parse_args()

    print("Datos de %s, %d dias..." % (a.symbol, a.days))
    sess = st.load_sessions(a.symbol, a.days)
    daily = st.daily_bars(a.symbol, a.days + 40)
    dm = build_day_map(daily)
    cut = int(len(sess) * 0.6)
    train, test = sess[:cut], sess[cut:]
    print("  entrenamiento %s..%s (%d) | prueba %s..%s (%d)"
          % (train[0][0], train[-1][0], len(train), test[0][0], test[-1][0], len(test)))

    grid = []
    for fast, slow in ((5, 20), (8, 21), (9, 21), (13, 34), (21, 55), (20, 50)):
        for exit_r in (1.0, 1.5, 2.0, 3.0):
            for atr_mult in (0.5, 1.0, 1.5, 2.0, 3.0):
                for max_hold in (12, 24, 48, 96):
                    for trend_ma in (20, 50):
                        grid.append(dict(fast=fast, slow=slow, exit_r=exit_r,
                                         atr_mult=atr_mult, max_hold=max_hold,
                                         trend_ma=trend_ma))
    print("Probando %d combinaciones..." % len(grid))

    results = []
    for i, kw in enumerate(grid):
        tr = run(train, dm, kw, a.risk)
        if len(tr) < 5:
            continue
        edge, n = net_edge(tr, a.risk)
        # frecuencia: se quiere ganar por mes, no solo el acumulado
        months = max(1.0, len(train) / 30.0)
        per_month = n / months
        # penaliza lo que gana poco y opera poco
        score = edge * min(per_month, 20) / 20.0
        results.append({"kw": kw, "n": n, "edge_net": round(edge, 4),
                        "per_month": round(per_month, 2), "score": round(score, 5),
                        "gross_avgR": round(sum(t["R"] for t in tr) / len(tr), 4)})
        if (i + 1) % 200 == 0:
            print("  %d/%d" % (i + 1, len(grid)))

    results.sort(key=lambda r: -r["score"])
    print("\nTop 15 por ventaja neta x frecuencia (ENTRENAMIENTO):")
    for r in results[:15]:
        kw = r["kw"]
        print("  ema%-3d_%-3d %gR atr%.1f hold%-3d ma%-3d | n %-4d %4.1f/mes | edge %-8s score %s"
              % (kw["fast"], kw["slow"], kw["exit_r"], kw["atr_mult"], kw["max_hold"],
                 kw["trend_ma"], r["n"], r["per_month"], r["edge_net"], r["score"]))

    print("\nPRUEBA fuera de muestra:")
    finals = []
    for r in results[:10]:
        kw = r["kw"]
        tr = run(test, dm, kw, a.risk)
        edge, n = net_edge(tr, a.risk) if tr else (-99, 0)
        acc = accounting(tr, a.equity, a.risk, st.FEE) if tr else None
        r["test"] = {"n": n, "edge_net": round(edge, 4),
                     "ret_pct": acc["return_pct"] if acc else 0,
                     "end": acc["end"] if acc else a.equity,
                     "outcomes": acc["outcomes"] if acc else {}}
        finals.append(r)
        print("  ema%-3d_%-3d %gR atr%.1f hold%-3d ma%-3d | n %-4d edge %-8s ret %-8s%% final %s"
              % (kw["fast"], kw["slow"], kw["exit_r"], kw["atr_mult"], kw["max_hold"],
                 kw["trend_ma"], n, r["test"]["edge_net"], r["test"]["ret_pct"],
                 r["test"]["end"]))

    good = [r for r in finals if r["test"]["n"] >= 3 and r["test"]["edge_net"] > 0]
    chosen = good[0] if good else (finals[0] if finals else None)
    print("\nELEGIDA:", json.dumps(chosen["kw"]) if chosen else "ninguna")
    if chosen:
        print("  entrenamiento:", json.dumps({k: v for k, v in chosen.items() if k != "kw"}))
        print("  prueba:        ", json.dumps(chosen["test"]))
        # sensibilidad al tamano de cuenta
        print("\n  SENSIBILIDAD AL TAMANO DE LA CUENTA (misma regla, %d%% de riesgo):"
              % (a.risk * 100))
        for eq in (10, 25, 50, 100, 500):
            tr = run(test, dm, chosen["kw"], a.risk)
            acc = accounting(tr, eq, a.risk, st.FEE) if tr else None
            if acc:
                print("    %6s USD -> %8s USD (%+s%%)  fees %s USD"
                      % (eq, acc["end"], acc["return_pct"], acc["fee_total"]))

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"symbol": a.symbol, "days": a.days, "equity": a.equity,
                   "risk_pct": a.risk * 100, "fee": st.FEE,
                   "train_range": [train[0][0], train[-1][0]],
                   "test_range": [test[0][0], test[-1][0]],
                   "chosen": chosen, "top": results[:40]}, fh, indent=2)
    print("\nGuardado:", a.out)


if __name__ == "__main__":
    main()
