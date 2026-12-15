"""Validacion walk-forward de la estrategia candidata, con la cuenta completa de dinero.

Tres pruebas, en este orden:
  1. WALK-FORWARD: varias ventanas que se corren, cada una elige sus parametros en
     su propia ventana previa y se prueba en la siguiente. Es lo mas parecido a
     como va a funcionar en el futuro.
  2. MULTI-PAR: la misma regla en BTC, ETH, SOL y BNB. Si solo funciona en uno, no funciona.
  3. CONTABILIDAD: desglose de cada trade con el fee real, para ver de donde sale el PnL.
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
import strategy_families as sf  # noqa: E402
from search_strategy import build_day_map  # noqa: E402
from search_families import _run_orb  # noqa: E402


def ema_cross_trades(sessions, day_map, fast=13, slow=34, exit_r=2.0, max_hold=96,
                     trend_ma=20, rsi_min=0, rsi_max=100, hour_from=0, hour_to=24,
                     atr_mult=1.0):
    """Cruce de medias intradia con filtro de tendencia diario."""
    trades = []
    for date, bars in sessions:
        ctx = day_map.get(date)
        if ctx is None:
            continue
        if trend_ma:
            ma = ctx.get("ma20") if trend_ma == 20 else ctx.get("ma50")
            if ma is None or ctx["close"] <= ma:
                continue
        r = ctx.get("rsi")
        if r is not None:
            if rsi_min and r < rsi_min:
                continue
            if rsi_max < 100 and r > rsi_max:
                continue
        hour = datetime.datetime.utcfromtimestamp(bars[0]["t"]).hour
        if not (hour_from <= hour < hour_to):
            continue
        closes = [b["c"] for b in bars]
        if len(closes) < slow + 2:
            continue
        ef = st.ema(closes[:slow], fast)
        es = st.ema(closes[:slow], slow)
        if ef is None or es is None:
            continue
        risk = ctx.get("atr")
        if not risk:
            continue
        for i in range(slow + 1, len(bars)):
            ef2 = st.ema(closes[:i], fast)
            es2 = st.ema(closes[:i], slow)
            if ef2 is None or es2 is None:
                break
            if not (ef <= es and ef2 > es2):
                continue
            entry = bars[i]["c"]
            stop = entry - atr_mult * risk
            if stop <= 0:
                break
            target = entry + exit_r * atr_mult * risk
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
                R = (cl - entry) / (atr_mult * risk)
            trades.append({"date": date, "entry": entry, "stop": stop, "target": target,
                           "outcome": outcome, "R": R,
                           "risk_pct": (atr_mult * risk) / entry * 100})
            break
    return trades


def accounting(trades, equity0, risk_pct, fee):
    """Cuenta detallada: de donde sale el PnL y cuanto se va en fees."""
    equity = equity0
    rows = []
    for t in trades:
        risk_usd = equity * risk_pct
        rpct = t.get("risk_pct") or risk_pct * 100
        notional = risk_usd / max(rpct / 100.0, 1e-6)
        gross = t["R"] * risk_usd
        fee_usd = notional * fee * 2.0
        net = gross - fee_usd
        equity += net
        rows.append({"date": t["date"], "outcome": t["outcome"], "R": round(t["R"], 3),
                     "gross": round(gross, 5), "fee": round(fee_usd, 5), "net": round(net, 5),
                     "equity": round(equity, 5)})
    outs = {}
    for t in trades:
        outs[t["outcome"]] = outs.get(t["outcome"], 0) + 1
    gross_total = sum(r["gross"] for r in rows)
    fee_total = sum(r["fee"] for r in rows)
    return {"rows": rows, "start": equity0, "end": round(equity, 5),
            "gross_total": round(gross_total, 5), "fee_total": round(fee_total, 5),
            "net_total": round(gross_total - fee_total, 5),
            "return_pct": round((equity / equity0 - 1) * 100, 3),
            "outcomes": outs,
            "fee_pct_of_capital": round(fee_total / equity0 * 100, 3)}


def walk_forward(sessions, day_map, folds=4, fold_len=30, params_grid=None):
    """Cada fold: entrena en los dias previos, elige la mejor regla, la prueba en los
    dias siguientes. Los resultados se encadenan como si fuera una sola operacion."""
    params_grid = params_grid or []
    all_test_trades = []
    log = []
    start = 0
    needed = max(len(params_grid[0]) if params_grid else 0, 0)
    for f in range(folds):
        train_end = len(sessions) - (folds - f) * fold_len
        train_start = max(0, train_end - fold_len * 2)
        train = sessions[train_start:train_end]
        test = sessions[train_end:train_end + fold_len]
        if len(train) < 20 or len(test) < 5:
            continue
        best, best_score, best_name = None, -1e9, None
        for name, kw in params_grid:
            tr = ema_cross_trades(train, day_map, **kw)
            if len(tr) < 3:
                continue
            sc = sum(t["R"] for t in tr) / len(tr)
            if sc > best_score:
                best_score, best, best_name = sc, kw, name
        if best is None:
            continue
        te = ema_cross_trades(test, day_map, **best)
        all_test_trades.extend(te)
        log.append({"fold": f, "train": [train[0][0], train[-1][0]],
                    "test": [test[0][0], test[-1][0]], "chosen": best_name,
                    "train_avgR": round(best_score, 4), "test_trades": len(te),
                    "test_avgR": round(sum(t["R"] for t in te) / len(te), 4) if te else 0})
        print("  fold %d: entreno %s..%s eligio %-28s test %s..%s -> %d trades avgR %.4f"
              % (f, train[0][0], train[-1][0], best_name, test[0][0], test[-1][0],
                 len(te), (sum(t["R"] for t in te) / len(te)) if te else 0))
    return all_test_trades, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=180)
    ap.add_argument("--equity", type=float, default=10.0)
    ap.add_argument("--risk", type=float, default=0.01)
    ap.add_argument("--symbols", default="BTCUSDT,ETHUSDT,SOLUSDT,BNBUSDT")
    ap.add_argument("--out", default=os.path.join(HERE, "state", "validation.json"))
    a = ap.parse_args()

    report = {"generated_at": datetime.datetime.utcnow().isoformat(),
              "equity": a.equity, "risk_pct": a.risk * 100, "fee": st.FEE}

    # ---------------- 1. multi-par con la regla base
    print("=== 1. LA MISMA REGLA EN VARIOS PARES (150 dias) ===")
    base_kw = dict(fast=13, slow=34, exit_r=2.0, max_hold=96, trend_ma=20)
    multi = []
    for sym in a.symbols.split(","):
        sym = sym.strip()
        try:
            sess = st.load_sessions(sym, 150)
            daily = st.daily_bars(sym, 190)
            dm = build_day_map(daily)
        except Exception as e:
            print("  %s: no se pudo descargar (%s)" % (sym, e))
            continue
        tr = ema_cross_trades(sess, dm, **base_kw)
        if len(tr) < 3:
            print("  %-10s sin operaciones" % sym)
            continue
        m = sf.evaluate(tr, a.equity, a.risk)
        acc = accounting(tr, a.equity, a.risk, st.FEE)
        multi.append({"symbol": sym, "trades": len(tr), "ret_pct": m["return_pct"],
                      "end_equity": m["end_equity"], "pf": m["profit_factor"],
                      "dd": m["max_dd_usd"], "win": m["win_rate"],
                      "outcomes": acc["outcomes"]})
        print("  %-10s %3d ops  win %5s%%  retorno %7s%%  capital %8s USD  PF %6s  DD %s"
              % (sym, len(tr), m["win_rate"], m["return_pct"], m["end_equity"],
                 m["profit_factor"], m["max_dd_usd"]))
    report["multi_symbol"] = multi

    # ---------------- 2. walk-forward en BTC
    print("\n=== 2. WALK-FORWARD EN BTC (4 folds) ===")
    sess = st.load_sessions("BTCUSDT", a.days)
    daily = st.daily_bars("BTCUSDT", a.days + 40)
    dm = build_day_map(daily)
    grid = []
    for fast, slow in ((9, 21), (13, 34), (8, 21), (21, 55)):
        for exit_r in (1.5, 2.0, 3.0):
            for atr_mult in (1.0, 1.5, 2.0):
                grid.append(("ema%d_%d_%gR_atr%.1f" % (fast, slow, exit_r, atr_mult),
                             dict(fast=fast, slow=slow, exit_r=exit_r, atr_mult=atr_mult,
                                  max_hold=96, trend_ma=20)))
    wf_trades, wf_log = walk_forward(sess, dm, folds=4, fold_len=30, params_grid=grid)
    if wf_trades:
        acc = accounting(wf_trades, a.equity, a.risk, st.FEE)
        m = sf.evaluate(wf_trades, a.equity, a.risk)
        report["walk_forward"] = {"log": wf_log, "trades": len(wf_trades),
                                  "return_pct": acc["return_pct"], "end_equity": acc["end"],
                                  "pf": m["profit_factor"], "dd": m["max_dd_usd"],
                                  "win": m["win_rate"], "outcomes": acc["outcomes"],
                                  "gross": acc["gross_total"], "fees": acc["fee_total"]}
        print("  TOTAL walk-forward: %d trades | retorno %s%% | capital final %s USD | fees %s USD"
              % (len(wf_trades), acc["return_pct"], acc["end"], acc["fee_total"]))
        print("  desglose:", acc["outcomes"])
    else:
        print("  sin operaciones en walk-forward")

    # ---------------- 3. contabilidad de la regla base
    print("\n=== 3. CONTABILIDAD (BTC, 150 dias, 10 USD) ===")
    sess150 = st.load_sessions("BTCUSDT", 150)
    dm150 = build_day_map(st.daily_bars("BTCUSDT", 190))
    tr = ema_cross_trades(sess150, dm150, **base_kw)
    acc = accounting(tr, a.equity, a.risk, st.FEE)
    print("  bruto %s USD | fees %s USD (%s%% del capital) | neto %s USD | retorno %s%%"
          % (acc["gross_total"], acc["fee_total"], acc["fee_pct_of_capital"],
             acc["net_total"], acc["return_pct"]))
    print("  outcomes:", acc["outcomes"])
    print("  capital: %s -> %s USD" % (acc["start"], acc["end"]))
    report["accounting"] = {k: v for k, v in acc.items() if k != "rows"}
    report["accounting"]["last10"] = acc["rows"][-10:]

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    print("\nGuardado:", a.out)


if __name__ == "__main__":
    main()
