"""Pipeline cripto completo: escanea, planifica, simula, controla el riesgo y opera en papel.

Es la traduccion del pack day-trader-skill a cripto:
  scanner -> exit -> timemachine -> budget -> risk -> broker(papel)

Ejecucion:
    python3 pipeline.py --symbol BTCUSDT            # una pasada completa
    python3 pipeline.py --scan --symbols BTC,ETH     # solo el escaner
    python3 pipeline.py --symbol BTCUSDT --live      # ademas pide la API key (lee el entorno)
"""
import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import binance_feed as bf  # noqa: E402
import crypto_core as cc  # noqa: E402

STATE_DIR = cc.STATE_DIR


# ------------------------------------------------------------------ escaner

def scan_universe(symbols=None, limit=8):
    """Aplica los setups del repo (breakout 20d, bull flag, MA20, RSI) a un universo cripto."""
    if symbols:
        universe = [{"symbol": s} for s in symbols]
    else:
        universe = bf.top_usdt_symbols(limit=limit + 4)
    hits = []
    for u in universe:
        sym = u["symbol"]
        try:
            tags, nums = cc.setups_for(sym)
        except Exception as e:
            hits.append({"symbol": sym, "error": str(e)[:120]})
            continue
        row = {"symbol": sym, "setups": tags, "metrics": nums,
               "last": u.get("last"), "change_pct": u.get("change_pct")}
        try:
            t = bf.ticker24(sym)
            row["last"] = t["last"]
            row["change_pct"] = t["change_pct"]
            row["high24"] = t["high"]
            row["low24"] = t["low"]
        except Exception:
            pass
        hits.append(row)
    scored = [h for h in hits if h.get("setups")]
    scored.sort(key=lambda h: (-len(h["setups"]), h.get("change_pct") or 0))
    return {"as_of": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
            "universe": len(hits), "hits": scored, "all": hits}


# ------------------------------------------------------------------ una pasada

def run_pass(symbol="BTCUSDT", days=45, replays=10000, seed=19, live=False, dry_run=False):
    cfg = cc.load_config()
    out = {"symbol": symbol, "as_of": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
           "mode": "live" if live else "paper", "steps": {}}

    # 1) mercado
    try:
        tick = bf.ticker24(symbol)
        filters = bf.exchange_filters(symbol)
    except Exception as e:
        return {"error": "no se pudo leer Binance: %s" % e, "symbol": symbol}
    out["steps"]["mercado"] = {"ticker": tick, "filtros": filters}

    # 2) escaner sobre el par
    try:
        tags, nums = cc.setups_for(symbol)
        out["steps"]["escaneo"] = {"setups": tags, "metricas": nums}
    except Exception as e:
        out["steps"]["escaneo"] = {"error": str(e)[:160]}

    # 3) sesiones y barra de hoy
    try:
        sess = cc.sessions(symbol, days=days)
    except Exception as e:
        return {"error": "no se pudieron descargar las velas: %s" % e, "symbol": symbol}
    if len(sess) < cc.tm.MIN_SESSIONS:
        return {"error": "solo %d dias completos de %s (se necesitan %d)"
                % (len(sess), symbol, cc.tm.MIN_SESSIONS), "symbol": symbol}
    out["steps"]["datos"] = {"sesiones_completas": len(sess),
                             "desde": sess[0][0], "hasta": sess[-1][0],
                             "barras_por_sesion": cc.SESSION_BARS}

    # 4) plan: hoy si ya hubo giro, si no el ultimo dia completo con giro
    plan, trig, entry_bars, source = None, None, None, None
    today = cc.today_bars(symbol)
    if len(today) >= cc.OR_MINUTES // 5 + 2:
        t = cc.find_trigger(today)
        if t:
            plan = cc.build_plan(symbol, today[0]["date"], t["bar"], t["price"], today)
            trig, entry_bars, source = t, today, "dia UTC en curso"
    if plan is None:
        for date, bars in reversed(sess):
            t = cc.find_trigger(bars)
            if t:
                plan = cc.build_plan(symbol, date, t["bar"], t["price"], bars)
                trig, entry_bars, source = t, bars, "ultimo dia completo con giro"
                break
    if not plan:
        out["steps"]["plan"] = {"estado": "sin giro de ruptura todavia"}
        return out
    out["steps"]["plan"] = {"plan": plan, "trigger": trig, "origen": source}

    # 5) time machine
    try:
        tm = cc.time_machine(symbol, plan, sess, replays=replays, seed=seed, entry_bars=entry_bars)
        out["steps"]["time_machine"] = {
            "veredicto": tm["verdict"], "notas": tm["verdict_notes"],
            "mc": {k: tm["mc"][k] for k in ("p_target", "p_stop", "p_neither", "p_green",
                                            "avg_R", "replays", "seed", "median_close",
                                            "p5_close", "p95_close", "bars_left")},
            "historia": {k: tm["history"].get(k) for k in
                         ("sessions", "triggered", "target", "stop", "close", "green", "avg_R")},
            "historial": tm["history"].get("trades", [])[-12:],
        }
    except Exception as e:
        out["steps"]["time_machine"] = {"error": str(e)[:200]}

    # 6) tamano + riesgo
    try:
        sizing = cc.size_position(plan, cfg, filters)
        led = cc.load_ledger()
        today = cc.today_summary(led)
        order = {"symbol": symbol, "side": "buy", "qty": sizing["qty"],
                 "type": "market", "time_in_force": "day", "plan": plan}
        verdict = cc.risk_check(order, plan, cfg, cc.portfolio_view(led, {symbol: tick["last"]}),
                                today, filters)
        out["steps"]["tamano"] = sizing
        out["steps"]["riesgo"] = {"veredicto": verdict["verdict"], "motivos": verdict["reasons"],
                                  "avisos": verdict["warnings"], "notas": verdict["info"],
                                  "max_loss_usdt": verdict["max_loss_usdt"],
                                  "notional_usdt": verdict["notional"]}
    except Exception as e:
        out["steps"]["riesgo"] = {"error": str(e)[:200]}
        return out

    # 7) ejecucion
    if dry_run:
        out["steps"]["ejecucion"] = {"estado": "simulado (dry run), no se registro nada"}
        return out

    if out["steps"]["riesgo"].get("veredicto") == "PASS":
        out["steps"]["ejecucion"] = execute(symbol, plan, sizing, cfg, live)
    else:
        out["steps"]["ejecucion"] = {"estado": "bloqueado por riesgo, no se opera",
                                     "motivos": out["steps"]["riesgo"]["motivos"]}

    # 8) cartera
    led = cc.load_ledger()
    prices = {symbol: bf.price(symbol)}
    out["steps"]["cartera"] = cc.portfolio_view(led, prices)
    out["steps"]["hoy"] = cc.today_summary(led)
    return out


def execute(symbol, plan, sizing, cfg, live=False):
    """Ejecucion en papel (o real, solo si live=True y hay API key)."""
    led = cc.load_ledger()
    now = datetime.datetime.utcnow().isoformat()
    day = plan["date"]
    if live:
        if not os.environ.get("BINANCE_API_KEY"):
            return {"estado": "live pedido pero no hay BINANCE_API_KEY en el entorno"}
        try:
            res = bf.place_order(symbol, "buy", sizing["qty"])
            return {"estado": "orden real enviada a Binance", "respuesta": res}
        except Exception as e:
            return {"estado": "fallo la orden real", "error": str(e)[:200]}
    # papel
    cost = sizing["notional"]
    if cost > led.get("cash", 0):
        return {"estado": "papel: sin efectivo suficiente"}
    led["cash"] = round(led.get("cash", 0) - cost, 2)
    led.setdefault("positions", []).append({
        "symbol": symbol, "qty": sizing["qty"], "entry": plan["entry"],
        "stop": plan["stop"], "target": plan["target"], "cost_usdt": cost,
        "max_loss_usdt": sizing["max_loss_usdt"], "opened": now, "date": day,
        "status": "open"})
    led.setdefault("trades", []).append({
        "date": day, "symbol": symbol, "side": "buy", "qty": sizing["qty"],
        "entry": plan["entry"], "stop": plan["stop"], "target": plan["target"],
        "cost_usdt": cost, "max_loss_usdt": sizing["max_loss_usdt"],
        "reward_risk": plan["reward_risk"], "pnl_usdt": 0.0, "status": "open",
        "opened": now, "notional": cost})
    cc.save_ledger(led)
    return {"estado": "papel: posicion abierta", "qty": sizing["qty"],
            "notional": cost, "max_loss_usdt": sizing["max_loss_usdt"],
            "stop": plan["stop"], "target": plan["target"]}


def close_paper_positions(symbol=None):
    """Cierra posiciones en papel al precio actual y registra el resultado."""
    led = cc.load_ledger()
    prices = {}
    for p in led.get("positions", []):
        if symbol and p["symbol"] != symbol:
            continue
        if p["symbol"] not in prices:
            prices[p["symbol"]] = bf.price(p["symbol"])
    closed = []
    for p in list(led.get("positions", [])):
        if symbol and p["symbol"] != symbol:
            continue
        px = prices[p["symbol"]]
        pnl = (px - p["entry"]) * p["qty"]
        led["cash"] = round(led.get("cash", 0) + px * p["qty"], 2)
        led["realized_pnl"] = round(led.get("realized_pnl", 0) + pnl, 2)
        led["positions"] = [x for x in led["positions"] if x is not p]
        for t in led.get("trades", []):
            if t.get("status") == "open" and t.get("symbol") == p["symbol"] \
                    and abs(t.get("entry", 0) - p["entry"]) < 1e-9 and t.get("opened") == p.get("opened"):
                t["status"] = "closed"
                t["pnl_usdt"] = round(pnl, 2)
                t["closed_at"] = datetime.datetime.utcnow().isoformat()
                t["close_price"] = px
        closed.append({"symbol": p["symbol"], "qty": p["qty"], "entry": p["entry"],
                       "close": px, "pnl_usdt": round(pnl, 2)})
    cc.save_ledger(led)
    return closed


# ------------------------------------------------------------------ CLI

def main():
    ap = argparse.ArgumentParser(description="Pipeline cripto Overmanager (day-trader-skill sobre Binance)")
    ap.add_argument("--symbol", default="BTCUSDT")
    ap.add_argument("--symbols", help="lista separada por comas para el escaner")
    ap.add_argument("--scan", action="store_true", help="solo escanea el universo")
    ap.add_argument("--days", type=int, default=45)
    ap.add_argument("--replays", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=19)
    ap.add_argument("--live", action="store_true", help="permite orden real (exige API key)")
    ap.add_argument("--dry-run", action="store_true", help="no registra nada")
    ap.add_argument("--close", action="store_true", help="cierra posiciones de papel")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    if a.close:
        res = close_paper_positions(a.symbol if a.symbol != "BTCUSDT" else None)
        print(json.dumps(res, indent=2))
        return 0

    if a.scan:
        syms = [s.strip().upper() for s in a.symbols.split(",")] if a.symbols else None
        res = scan_universe(syms)
        print(json.dumps(res, indent=2) if a.json else format_scan(res))
        return 0

    res = run_pass(a.symbol, days=a.days, replays=a.replays, seed=a.seed,
                   live=a.live, dry_run=a.dry_run)
    if a.json:
        print(json.dumps(res, indent=2))
    else:
        print(format_report(res))
    return 0


def format_scan(res):
    lines = ["Escaner cripto - %s" % res["as_of"], "Universo: %d pares" % res["universe"], ""]
    if not res["hits"]:
        lines.append("Ningun par cumple un setup ahora mismo.")
    for h in res["hits"]:
        lines.append("%-12s %-28s ultimo %s  24h %+.2f%%" % (
            h["symbol"], ",".join(h["setups"]),
            ("%.2f" % h["last"]) if h.get("last") else "-", h.get("change_pct") or 0))
    return "\n".join(lines)


def format_report(res):
    if res.get("error"):
        return "ERROR: %s" % res["error"]
    L = []
    sym = res["symbol"]
    L.append("=== %s | modo %s | %s ===" % (sym, res["mode"], res["as_of"]))
    m = res["steps"].get("mercado", {}).get("ticker", {})
    if m:
        L.append("Mercado: %.2f USDT (24h %+.2f%%, rango %.2f - %.2f)"
                 % (m["last"], m["change_pct"], m["low"], m["high"]))
    sc = res["steps"].get("escaneo", {})
    if sc.get("setups"):
        L.append("Setups del escaner: %s" % ", ".join(sc["setups"]))
    d = res["steps"].get("datos")
    if d:
        L.append("Datos: %d sesiones completas (%s a %s), %d barras de 5m por dia"
                 % (d["sesiones_completas"], d["desde"], d["hasta"], d["barras_por_sesion"]))
    pl = res["steps"].get("plan", {})
    if pl.get("plan"):
        p = pl["plan"]
        L.append("Plan: entrada %.2f | stop %.2f | objetivo %.2f | R:R %.2f | %s"
                 % (p["entry"], p["stop"], p["target"], p["reward_risk"], p["entry_time"]))
        L.append("      rango de apertura %.2f - %.2f (%d min)" % (
            p["opening_range"]["high"], p["opening_range"]["low"], p["opening_range"]["minutes"]))
    else:
        L.append("Plan: %s" % pl.get("estado", "-"))
    tm = res["steps"].get("time_machine", {})
    if tm.get("mc"):
        mc = tm["mc"]
        L.append("Time Machine (%d replays): objetivo %.1f%% | stop %.1f%% | ninguno %.1f%% | R medio %s"
                 % (mc["replays"], 100 * mc["p_target"], 100 * mc["p_stop"],
                    100 * mc["p_neither"], mc["avg_R"]))
        L.append("  Veredicto: %s" % tm.get("veredicto"))
        h = tm.get("historia", {})
        if h.get("triggered"):
            L.append("  Historia real: %d/%d dias disparo -> objetivo %d, stop %d, R medio %s"
                     % (h["triggered"], h["sessions"], h["target"], h["stop"], h["avg_R"]))
    elif tm.get("error"):
        L.append("Time Machine: %s" % tm["error"])
    sz = res["steps"].get("tamano")
    if sz:
        L.append("Tamano: %.8f %s (%.2f USDT), perdida maxima %.2f USDT"
                 % (sz["qty"], sym, sz["notional"], sz["max_loss_usdt"]))
    rk = res["steps"].get("riesgo", {})
    if rk.get("veredicto"):
        L.append("Riesgo: %s" % rk["veredicto"])
        for m2 in rk.get("motivos", []):
            L.append("  - %s" % m2)
    ex = res["steps"].get("ejecucion", {})
    if ex:
        L.append("Ejecucion: %s" % ex.get("estado"))
    ca = res["steps"].get("cartera")
    if ca:
        L.append("Cartera: efectivo %.2f | patrimonio %.2f | PnL realizado %.2f"
                 % (ca["cash"], ca["equity_usdt"], ca["realized_pnl"]))
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
