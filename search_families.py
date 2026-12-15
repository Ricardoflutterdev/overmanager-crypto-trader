"""Explora las familias A-E y mide el resultado NETO con comisiones, para 10 USD y 500 USD."""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import strategy as st  # noqa: E402
import strategy_families as sf  # noqa: E402
from search_strategy import build_day_map  # noqa: E402


def candidates():
    """(nombre, funcion que devuelve los trades) para cada combinacion."""
    out = []

    # A. ruptura del rango (familia del pack) con filtro de tendencia
    for trend_ma in (0, 20, 50):
        for atr_mult in (0.5, 1.0, 2.0):
            for target_r in (1.5, 2.0, 3.0):
                for or_minutes in (15, 30, 60):
                    name = "A_orb_ma%d_atr%.1f_%gR_or%d" % (trend_ma, atr_mult, target_r, or_minutes)
                    out.append((name, lambda t=trend_ma, a=atr_mult, r=target_r, o=or_minutes:
                                _run_orb(sessions, day_map, t, a, r, o)))
    # B. Bollinger
    for n in (20, 40):
        for k in (2.0, 2.5):
            for exit_r in (1.0, 2.0):
                for side in ("long", "short"):
                    name = "B_boll_n%d_k%.1f_%gR_%s" % (n, k, exit_r, side)
                    out.append((name, lambda n=n, k=k, r=exit_r, s=side:
                                sf.family_bollinger(sessions, day_map, n, k, r, 48, 0, s)))
    # C. Bollinger con filtro de tendencia
    for n in (20,):
        for k in (2.0, 2.5):
            for exit_r in (1.5, 2.0, 3.0):
                name = "C_bolltrend_n%d_k%.1f_%gR" % (n, k, exit_r)
                out.append((name, lambda n=n, k=k, r=exit_r:
                            sf.family_bollinger(sessions, day_map, n, k, r, 48, 20, "long")))
    # D. hora fija
    for hour in range(0, 24, 2):
        for exit_r in (1.0, 2.0, 3.0):
            name = "D_hour%02d_%gR" % (hour, exit_r)
            out.append((name, lambda h=hour, r=exit_r:
                        sf.family_hour(sessions, day_map, h, r, 48, 1.0)))
    # E. cruce de medias
    for fast, slow in ((9, 21), (13, 34), (5, 20)):
        for exit_r in (1.5, 2.0, 3.0):
            for trend_ma in (0, 20):
                name = "E_ema%d_%d_%gR_ma%d" % (fast, slow, exit_r, trend_ma)
                out.append((name, lambda f=fast, s=slow, r=exit_r, t=trend_ma:
                            sf.family_ema_cross(sessions, day_map, f, s, r, 96, t)))
    return out


def _run_orb(sessions, day_map, trend_ma, atr_mult, target_r, or_minutes):
    p = st.Params(trend_ma=trend_ma, atr_mult=atr_mult, target_r=target_r,
                  or_minutes=or_minutes, max_hold=96)
    # reutiliza el motor del pack: convertimos la sesion en trades
    import datetime
    trades = []
    for date, bars in sessions:
        ctx = dict(day_map.get(date) or {})
        if not ctx:
            continue
        ctx["hour"] = datetime.datetime.utcfromtimestamp(bars[0]["t"]).hour
        if p.trend_ma:
            ma = ctx.get("ma20") if p.trend_ma == 20 else ctx.get("ma50")
            if ma is None or ctx["close"] <= ma:
                continue
        n_or = max(1, p.or_minutes // 5)
        or_high = max(b["h"] for b in bars[:n_or])
        or_low = min(b["l"] for b in bars[:n_or])
        a = ctx.get("atr")
        if not a:
            continue
        for i in range(n_or, len(bars)):
            if bars[i]["c"] <= or_high:
                continue
            entry = bars[i]["c"]
            stop = entry - atr_mult * a
            if stop <= 0:
                break
            target = entry + target_r * (entry - stop)
            end = min(len(bars) - 1, i + p.max_hold)
            outcome, R = None, None
            for j in range(i + 1, end + 1):
                bj = bars[j]
                if bj["l"] <= stop:
                    outcome, R = "stop", -1.0
                    break
                if bj["h"] >= target:
                    outcome, R = "target", target_r
                    break
            if outcome is None:
                cl = bars[end]["c"]
                outcome = "close"
                R = (cl - entry) / (entry - stop)
            trades.append({"date": date, "entry": entry, "stop": stop, "target": target,
                           "outcome": outcome, "R": R,
                           "risk_pct": (entry - stop) / entry * 100})
            break
    return trades


def main():
    global sessions, day_map
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--days", type=int, default=150)
    ap.add_argument("--out", default=os.path.join(HERE, "state", "families_search.json"))
    a = ap.parse_args()

    print("Descargando %d dias de %s..." % (a.days, a.symbol))
    sessions = st.load_sessions(a.symbol, a.days)
    daily = st.daily_bars(a.symbol, a.days + 40)
    day_map = build_day_map(daily)
    print("  %d sesiones | %d dias" % (len(sessions), len(daily)))

    cands = candidates()
    print("Evaluando %d candidatas sobre la historia completa (bruto y neto):" % len(cands))
    rows = []
    for i, (name, fn) in enumerate(cands):
        try:
            tr = fn()
        except Exception as e:
            print("  %s fallo: %s" % (name, e))
            continue
        if len(tr) < 5:
            continue
        m10 = sf.evaluate(tr, 10.0, 0.01)
        m500 = sf.evaluate(tr, 500.0, 0.01)
        rows.append({"name": name, "n": len(tr),
                     "avg_R": round(sum(t["R"] for t in tr) / len(tr), 4),
                     "win": round(sum(1 for t in tr if t["R"] > 0) / len(tr) * 100, 1),
                     "ret10": m10["return_pct"], "end10": m10["end_equity"],
                     "pf10": m10["profit_factor"], "dd10": m10["max_dd_usd"],
                     "ret500": m500["return_pct"], "pf500": m500["profit_factor"],
                     "dd500": m500["max_dd_usd"]})
        if (i + 1) % 40 == 0:
            print("  %d/%d" % (i + 1, len(cands)))

    rows.sort(key=lambda r: -r["ret10"])
    print("\nTop 15 por retorno NETO con 10 USD (1%% de riesgo por trade, fees reales):")
    print("  %-34s %4s %7s %6s %8s %8s %8s" % ("estrategia", "n", "win%", "avgR", "ret10%", "PF10", "DD10"))
    for r in rows[:15]:
        print("  %-34s %4d %6s %7s %8s %8s %8s" % (
            r["name"], r["n"], r["win"], r["avg_R"], r["ret10"], r["pf10"], r["dd10"]))

    best = rows[0] if rows else None
    if best:
        print("\nMejor: %s | con 500 USD: %s%% | con 10 USD: %s%%"
              % (best["name"], best["ret500"], best["ret10"]))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump({"symbol": a.symbol, "days": a.days, "rows": rows}, fh, indent=2)
    print("Guardado:", a.out)


if __name__ == "__main__":
    main()
