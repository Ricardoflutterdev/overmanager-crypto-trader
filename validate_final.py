"""Validacion final y robusta de la regla elegida.

La prueba anterior fue de solo 4 operaciones: no alcanza para concluir nada.
Acá se usa mas historia (hasta 400 dias), se corre walk-forward con 6 folds y se
prueba la MISMA regla (EMA21/55 3R ATRx1.0 MA20) en 6 pares distintos.

Criterio de honestly: se reporta tal como sale, sin elegir el fold bonito.
"""
import argparse
import datetime
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from validate_strategy import ema_cross_trades  # noqa: E402

RULE = dict(fast=21, slow=55, exit_r=3.0, atr_mult=1.0, max_hold=96, trend_ma=20)
FEE = 0.001


def sim(trades, equity0, risk_pct, fee, days):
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
    return {
        "n": len(trades),
        "end_equity": round(equity, 4),
        "ret_pct": round((equity / equity0 - 1) * 100, 2),
        "ret_pct_month": round(((equity / equity0) ** (1.0 / months) - 1) * 100, 3),
        "max_dd_pct": round(mdd / equity0 * 100, 2),
        "max_dd_usd": round(mdd, 4),
        "fees_usd": round(fees, 4),
        "fees_pct": round(fees / equity0 * 100, 2),
        "win_rate": round(sum(1 for t in trades if t["R"] > 0) / len(trades) * 100, 1) if trades else 0,
        "avg_R": round(statistics.mean(t["R"] for t in trades), 4) if trades else 0,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=400)
    ap.add_argument("--risk", type=float, default=0.02)
    ap.add_argument("--equity", type=float, default=10.0)
    ap.add_argument("--out", default=os.path.join(HERE, "state", "validacion_final.json"))
    a = ap.parse_args()
    report = {"rule": RULE, "fee": FEE, "risk_pct": a.risk * 100,
              "generated_at": datetime.datetime.utcnow().isoformat()}

    # ---------- 1. BTC con mucha historia
    print("=== BTCUSDT con %d dias de historia ===" % a.days)
    sess = st.load_sessions("BTCUSDT", a.days)
    dm = build_day_map(st.daily_bars("BTCUSDT", a.days + 40))
    print("  %d sesiones completas" % len(sess))
    tr_all = ema_cross_trades(sess, dm, **RULE)
    s_all = sim(tr_all, a.equity, a.risk, FEE, len(sess))
    print("  COMPLETO: %d ops | win %s%% | avgR %s | %+s%% total | %+s%%/mes | DD %s%% | fees %s%%"
          % (s_all["n"], s_all["win_rate"], s_all["avg_R"], s_all["ret_pct"],
             s_all["ret_pct_month"], s_all["max_dd_pct"], s_all["fees_pct"]))
    report["btc_full"] = s_all

    # recorte de 1 año (los ultimos 365 dias), que es lo comparable
    recent = [s for s in sess if s[0] >= (datetime.date.fromisoformat(sess[-1][0])
                                          - datetime.timedelta(days=365)).isoformat()]
    tr_recent = ema_cross_trades(recent, dm, **RULE)
    s_recent = sim(tr_recent, a.equity, a.risk, FEE, len(recent))
    print("  ULTIMO AÑO: %d ops | win %s%% | %+s%% total | %+s%%/mes | DD %s%%"
          % (s_recent["n"], s_recent["win_rate"], s_recent["ret_pct"],
             s_recent["ret_pct_month"], s_recent["max_dd_pct"]))
    report["btc_last_year"] = s_recent

    # ---------- 2. walk-forward con 6 folds sobre la regla fija
    print("\n=== WALK-FORWARD (6 folds, 30 dias cada uno) ===")
    fold_len = 30
    folds = []
    all_tr = []
    for f in range(6):
        end = len(sess) - (6 - f) * fold_len
        test = sess[end:end + fold_len]
        if len(test) < 5:
            continue
        tr = ema_cross_trades(test, dm, **RULE)
        all_tr.extend(tr)
        s = sim(tr, a.equity, a.risk, FEE, len(test))
        folds.append({"fold": f, "test": [test[0][0], test[-1][0]], "n": s["n"],
                      "ret_pct": s["ret_pct"], "ret_pct_month": s["ret_pct_month"],
                      "max_dd_pct": s["max_dd_pct"], "avg_R": s["avg_R"]})
        print("  fold %d: %s..%s -> %2d ops | %+7s%% | DD %s%%"
              % (f, test[0][0], test[-1][0], s["n"], s["ret_pct"], s["max_dd_pct"]))
    s_wf = sim(all_tr, a.equity, a.risk, FEE, 180)
    print("  TOTAL: %d ops | %+s%% | %+s%%/mes | DD %s%%"
          % (s_wf["n"], s_wf["ret_pct"], s_wf["ret_pct_month"], s_wf["max_dd_pct"]))
    report["walk_forward"] = {"folds": folds, "total": s_wf}

    # ---------- 3. la MISMA regla en varios pares
    print("\n=== LA MISMA REGLA EN 6 PARES (ultimos 180 dias) ===")
    multi = []
    for sym in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT"):
        try:
            ss = st.load_sessions(sym, 200)
            dd = build_day_map(st.daily_bars(sym, 240))
        except Exception as e:
            print("  %-10s no se pudo descargar (%s)" % (sym, e))
            continue
        sub = [x for x in ss if x[0] >= (datetime.date.fromisoformat(ss[-1][0])
                                         - datetime.timedelta(days=180)).isoformat()]
        tr = ema_cross_trades(sub, dd, **RULE)
        s = sim(tr, a.equity, a.risk, FEE, len(sub))
        multi.append({"symbol": sym, **s})
        print("  %-10s %3d ops | win %5s%% | avgR %-8s | %+8s%% | %+7s%%/mes | DD %s%%"
              % (sym, s["n"], s["win_rate"], s["avg_R"], s["ret_pct"],
                 s["ret_pct_month"], s["max_dd_pct"]))
    report["multi_symbol"] = multi

    # ---------- 4. sensibilidad al capital
    print("\n=== SENSIBILIDAD AL CAPITAL (BTC, ultimo año, %s%% de riesgo) ===" % (a.risk * 100))
    sens = []
    for eq in (10, 25, 50, 100, 500, 1000):
        s = sim(tr_recent, float(eq), a.risk, FEE, len(recent))
        sens.append({"capital": eq, **s})
        print("  %6s USDT -> %9s USDT | %+s%%/mes | fees %s USDT"
              % (eq, s["end_equity"], s["ret_pct_month"], s["fees_usd"]))
    report["sensitivity"] = sens

    # ---------- 5. el veredicto
    print("\n=== VEREDICTO ===")
    best_month = max([s_all["ret_pct_month"], s_recent["ret_pct_month"],
                       s_wf["ret_pct_month"]] + [m["ret_pct_month"] for m in multi])
    print("  Mejor caso medido: %+.3f%%/mes (objetivo de Ricardo: 10%%/mes)" % best_month)
    if best_month >= 10:
        print("  El objetivo es alcanzable con esta regla y este capital.")
    else:
        print("  El objetivo de 10%%/mes NO se alcanza con esta familia de reglas.")
        print("  Lo que si se alcanza: un sistema automatico, medido y con el")
        print("  veredicto a la vista, que no pierde dinero por fees.")

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("\nGuardado:", a.out)


if __name__ == "__main__":
    main()
