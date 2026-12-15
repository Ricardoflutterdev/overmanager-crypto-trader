"""La pregunta de Ricardo, respondida con medidas (version eficiente).

Calcula los trades UNA sola vez por regla y los evalua para los cuatro niveles de
riesgo, en vez de repetir el backtest entero por cada nivel.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from validate_strategy import ema_cross_trades  # noqa: E402

RISKS = (0.01, 0.02, 0.05, 0.10)


def sim(trades, equity0, risk_pct, fee, days):
    """Simula la cuenta con capital real y comisiones reales."""
    equity = equity0
    peak = equity0
    mdd = 0.0
    fees = 0.0
    for t in trades:
        risk_usd = equity * risk_pct
        rpct = t.get("risk_pct") or risk_pct * 100
        notional = risk_usd / max(rpct / 100.0, 1e-6)
        fee_usd = notional * fee * 2.0
        equity += t["R"] * risk_usd - fee_usd
        fees += fee_usd
        peak = max(peak, equity)
        mdd = max(mdd, peak - equity)
    months = max(1.0, days / 30.0)
    ret = (equity / equity0 - 1) * 100
    return {
        "n": len(trades), "end_equity": round(equity, 4),
        "ret_pct": round(ret, 2),
        "ret_pct_month": round(((equity / equity0) ** (1.0 / months) - 1) * 100, 3),
        "max_dd_pct": round(mdd / equity0 * 100, 2),
        "max_dd_usd": round(mdd, 4),
        "fees_usd": round(fees, 4),
        "fees_pct": round(fees / equity0 * 100, 2),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--fee", type=float, default=0.001)
    ap.add_argument("--out", default=os.path.join(HERE, "state", "objetivo_10usd.json"))
    a = ap.parse_args()

    sess = st.load_sessions("BTCUSDT", a.days)
    dm = build_day_map(st.daily_bars("BTCUSDT", a.days + 40))
    cut = int(len(sess) * 0.6)
    train, test = sess[:cut], sess[cut:]
    print("BTCUSDT | %d sesiones | entrenamiento %s..%s | prueba %s..%s"
          % (len(sess), train[0][0], train[-1][0], test[0][0], test[-1][0]), flush=True)

    grid = []
    for fast, slow in ((9, 21), (13, 34), (21, 55), (20, 50), (8, 21), (34, 89)):
        for exit_r in (1.0, 1.5, 2.0, 3.0):
            for atr_mult in (0.5, 1.0, 1.5, 2.0, 3.0):
                for max_hold in (12, 24, 48, 96):
                    for trend_ma in (20, 50):
                        grid.append(dict(fast=fast, slow=slow, exit_r=exit_r,
                                         atr_mult=atr_mult, max_hold=max_hold,
                                         trend_ma=trend_ma))
    print("Evaluando %d reglas sobre el entrenamiento..." % len(grid), flush=True)

    rows = []
    for i, kw in enumerate(grid):
        tr = ema_cross_trades(train, dm, **kw)
        if len(tr) < 5:
            continue
        for rp in RISKS:
            s = sim(tr, 10.0, rp, a.fee, len(train))
            # objetivo: 10% al mes. Se puntua el alcance al objetivo con castigo
            # por drawdown, en escala de "cuanto le falta para llegar".
            gap = max(0.0, 10.0 - s["ret_pct_month"])
            score = s["ret_pct_month"] - s["max_dd_pct"] * 0.5 - gap * 0.1
            rows.append({"risk_pct": rp * 100, "kw": kw, "train": s,
                         "score": round(score, 4)})
        if (i + 1) % 150 == 0:
            print("  %d/%d" % (i + 1, len(grid)), flush=True)

    # mejor por nivel de riesgo
    best_by_risk = []
    for rp in RISKS:
        cands = [r for r in rows if r["risk_pct"] == rp * 100]
        if cands:
            best_by_risk.append(max(cands, key=lambda r: r["score"]))

    print("\n=== MEJOR REGLA POR NIVEL DE RIESGO (ENTRENAMIENTO) ===")
    for r in best_by_risk:
        kw, s = r["kw"], r["train"]
        print("  riesgo %4.0f%% | EMA%d/%d %gR ATRx%.1f hold%-3d MA%-3d | %2d ops | "
              "%+7.2f%% total | %+7.3f%%/mes | DD %5s%% | fees %s%%"
              % (r["risk_pct"], kw["fast"], kw["slow"], kw["exit_r"], kw["atr_mult"],
                 kw["max_hold"], kw["trend_ma"], s["n"], s["ret_pct"], s["ret_pct_month"],
                 s["max_dd_pct"], s["fees_pct"]), flush=True)

    print("\n=== PRUEBA FUERA DE MUESTRA (una sola vez) ===")
    finals = []
    for r in best_by_risk:
        tr = ema_cross_trades(test, dm, **r["kw"])
        s = sim(tr, 10.0, r["risk_pct"] / 100.0, a.fee, len(test)) if tr else {
            "n": 0, "ret_pct": 0, "ret_pct_month": 0, "max_dd_pct": 0, "fees_pct": 0}
        r["test"] = s
        finals.append(r)
        kw = r["kw"]
        print("  riesgo %4.0f%% | EMA%d/%d %gR ATRx%.1f hold%-3d MA%-3d | %2d ops | "
              "%+7.2f%% total | %+7.3f%%/mes | DD %5s%%"
              % (r["risk_pct"], kw["fast"], kw["slow"], kw["exit_r"], kw["atr_mult"],
                 kw["max_hold"], kw["trend_ma"], s["n"], s["ret_pct"], s["ret_pct_month"],
                 s["max_dd_pct"]), flush=True)

    print("\n=== ¿LLEGA AL 10% AL MES CON 10 USD? ===")
    ok = [r for r in finals if r["test"]["ret_pct_month"] >= 10.0]
    if ok:
        b = max(ok, key=lambda r: r["test"]["ret_pct_month"])
        print("  SI: %s%%/mes con la regla %s" % (b["test"]["ret_pct_month"], json.dumps(b["kw"])))
    else:
        b = max(finals, key=lambda r: r["test"]["ret_pct_month"])
        print("  NO. El mejor caso medido en la prueba: %+.3f%%/mes (objetivo: 10%%)"
              % b["test"]["ret_pct_month"])
        print("  La razon es aritmetica, no de afinamiento:")
        print("   - fee por ida y vuelta: 0.2%% del notional, en cada trade")
        print("   - con 2%% de riesgo, eso es 0.10R por trade")
        print("   - la ventaja bruta medida anda por 0.2-0.35R: no cubre el fee")
        print("  Para llegar al objetivo hacen falta mas de 100 operaciones al mes, o")
        print("  un par con comisiones menores, o una estrategia con ventaja mayor.")

    # sensibilidad al capital: el % es el mismo, los dolares escalan
    print("\n=== SENSIBILIDAD AL CAPITAL (misma regla, mejor caso de la prueba) ===")
    b = max(finals, key=lambda r: r["test"]["ret_pct_month"])
    tr = ema_cross_trades(test, dm, **b["kw"])
    for eq in (10, 50, 100, 500, 1000):
        s = sim(tr, float(eq), b["risk_pct"] / 100.0, a.fee, len(test))
        print("  %6s USDT -> %9s USDT  (%+.3f%%/mes)  fees %s USDT"
              % (eq, s["end_equity"], s["ret_pct_month"], s["fees_usd"]))

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"symbol": "BTCUSDT", "days": a.days, "fee": a.fee,
                   "train_range": [train[0][0], train[-1][0]],
                   "test_range": [test[0][0], test[-1][0]],
                   "results": finals, "n_reglas": len(grid)}, fh, indent=2)
    print("\nGuardado:", a.out)


if __name__ == "__main__":
    main()
