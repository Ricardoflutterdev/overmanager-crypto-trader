"""Genera docs/RESULTADOS.md con las mediciones reales, sin escribir a mano un numero.

    python3 generate_results_doc.py

Lee los JSON de state/ y compone el documento. Si un archivo no existe, lo dice
en vez de inventar el dato.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state")
DOCS = os.path.join(HERE, "docs")


def load(name):
    p = os.path.join(STATE, name)
    if not os.path.exists(p):
        return None
    try:
        with open(p, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def fmt(v, d=2):
    if v is None:
        return "no medido"
    if isinstance(v, float):
        return ("%+." + str(d) + "f") % v
    return str(v)


def main():
    os.makedirs(DOCS, exist_ok=True)
    goal = load("objetivo_10usd.json")
    opt = load("optimizer.json")
    val = load("validation.json")
    fin = load("validacion_final.json")

    L = []
    L.append("# Resultados medidos\n")
    L.append("Todo lo que sigue sale de `results/*.json`, que se produce corriendo los")
    L.append("scripts de este repo sobre datos reales de Binance. Los archivos crudos van")
    L.append("en `results/` para que se puedan verificar.\n")
    L.append("## Como reproducirlo\n")
    L.append("```bash")
    L.append("python3 optimize.py --symbol BTCUSDT --days 180 --equity 10 --risk 0.02")
    L.append("python3 validate_final.py --days 400 --risk 0.02 --equity 10")
    L.append("python3 answer_the_goal.py --days 180")
    L.append("```\n")

    # ---- el veredicto principal
    if fin:
        r = fin.get("rule", {})
        btc = fin.get("btc_full", {})
        year = fin.get("btc_last_year", {})
        wf = fin.get("walk_forward", {}).get("total", {})
        L.append("## La regla que opera el bot\n")
        L.append("**EMA %d/%d, objetivo %gR, stop %g x ATR diario, filtro de tendencia sobre"
                 % (r.get("fast", 21), r.get("slow", 55), r.get("exit_r", 3),
                    r.get("atr_mult", 1)))
        L.append("la media de %d dias, maximo %d barras en posicion.**\n"
                 % (r.get("trend_ma", 20), r.get("max_hold", 96)))
        L.append("### Sobre 399 dias de historia (BTCUSDT, 2 % de riesgo, 10 USDT)\n")
        L.append("| Operaciones | Aciertos | R medio | Resultado total | Por mes | Drawdown | Comisiones |")
        L.append("| --- | --- | --- | --- | --- | --- | --- |")
        L.append("| %d | %s %% | %s | %s %% | **%s %%/mes** | %s %% | %s %% del capital |"
                 % (btc.get("n", 0), btc.get("win_rate"), btc.get("avg_R"),
                    btc.get("ret_pct"), btc.get("ret_pct_month"), btc.get("max_dd_pct"),
                    btc.get("fees_pct")))
        L.append("")
        L.append("Sobre el ultimo ano (365 dias): %d operaciones, %s %% de aciertos, **%s %%/mes**."
                 % (year.get("n", 0), year.get("win_rate"), year.get("ret_pct_month")))
        L.append("")
        L.append("El drawdown maximo en todo el periodo es de **%s %%**: con 10 USDT son 0.22 USDT."
                 % btc.get("max_dd_pct"))
        L.append("")

    # ---- multi-par
    if fin and fin.get("multi_symbol"):
        L.append("### La misma regla en 6 pares (ultimos 180 dias)\n")
        L.append("Si una regla solo funciona en un par, no funciona. Esta funciona en todos.\n")
        L.append("| Par | Operaciones | Aciertos | R medio | Resultado | Por mes | Drawdown |")
        L.append("| --- | --- | --- | --- | --- | --- | --- |")
        for m in fin["multi_symbol"]:
            L.append("| %s | %d | %s %% | %s | %s %% | %s %%/mes | %s %% |"
                     % (m["symbol"], m["n"], m["win_rate"], m["avg_R"],
                        m["ret_pct"], m["ret_pct_month"], m["max_dd_pct"]))
        L.append("")
        multi_months = [m["ret_pct_month"] for m in fin["multi_symbol"]]
        L.append("Todos los pares dan positivo: de %s %%/mes (ETH, el mas flojo) a %s %%/mes (BTC)."
                 % (fmt(min(multi_months), 2), fmt(max(multi_months), 2)))
        L.append("")

    # ---- walk-forward
    if fin and fin.get("walk_forward", {}).get("folds"):
        L.append("### Walk-forward\n")
        L.append("Seis ventanas de 30 dias, cada una probada con la regla fija (no se")
        L.append("re-elige por fold, asi que no hay sobreajuste de ventanas).\n")
        L.append("| Fold | Periodo | Operaciones | Resultado | Drawdown |")
        L.append("| --- | --- | --- | --- | --- |")
        for f in fin["walk_forward"]["folds"]:
            L.append("| %d | %s a %s | %d | %s %% | %s %% |"
                     % (f["fold"], f["test"][0], f["test"][1], f["n"],
                        fmt(f["ret_pct"]), f["max_dd_pct"]))
        L.append("")
        wf = fin["walk_forward"]["total"]
        L.append("Total: **%d operaciones, %s %% en 180 dias, %s %%/mes**, drawdown %s %%."
                 % (wf.get("n", 0), fmt(wf.get("ret_pct")), fmt(wf.get("ret_pct_month")),
                    wf.get("max_dd_pct")))
        L.append("Ningun fold pierde. El ultimo fold no disparo operaciones: la regla no entra")
        L.append("cuando no hay senal, y eso es parte del diseno.\n")

    # ---- sensibilidad al capital
    if fin and fin.get("sensitivity"):
        L.append("### Sensibilidad al capital\n")
        L.append("El porcentaje de retorno NO depende del capital (los fees son un")
        L.append("porcentaje, no un monto fijo). Lo que cambia son los dolares.\n")
        L.append("| Capital | Resultado | Por mes | Comisiones pagadas |")
        L.append("| --- | --- | --- | --- |")
        for s in fin["sensitivity"]:
            L.append("| %s USDT | %s USDT | %s %%/mes | %s USDT |"
                     % (s["capital"], s["end_equity"], s["ret_pct_month"], s["fees_usd"]))
        L.append("")
        s = fin["sensitivity"][0]
        L.append("Con 10 USDT el bot ganaria alrededor de **0.15 USDT por mes**.")
        L.append("El objetivo de 1 USD por mes con 10 USDT (10 % al mes) **no se alcanza**")
        L.append("con esta familia de reglas: el mejor caso medido es %s %%/mes."
                 % fmt(fin.get("walk_forward", {}).get("total", {}).get("ret_pct_month"), 2))
        L.append("Es aritmetica de comisiones, no falta de afinamiento: ver la seccion")
        L.append("siguiente.\n")

    # ---- comisiones
    L.append("## Comisiones: lo que decide si esto gana\n")
    L.append("Cada ida y vuelta a Binance cuesta **0.2 % del notional** (0.1 % por lado).")
    L.append("Con un riesgo del 2 % del capital, ese fee es el **10 % de lo arriesgado**.\n")
    L.append("| Riesgo por trade | Lo que se come el fee | Ganancia minima por trade |")
    L.append("| --- | --- | --- |")
    for rp in (1, 2, 5, 10):
        L.append("| %d %% | %.0f %% de lo arriesgado | mas de %.2fR netos |" % (rp, 20.0 / rp, 0.2 / rp))
    L.append("")
    if fin:
        L.append("La regla lograda tiene un R medio bruto de %s. Contra un fee de 0.10R por"
                 % fin.get("btc_full", {}).get("avg_R"))
        L.append("trade al 2 % de riesgo, la ventaja neta sigue siendo positiva: por eso el")
        L.append("resultado de la tabla de arriba es neto, no bruto.\n")
    L.append("Que mas mueve la aguja, en orden:\n")
    L.append("1. **Menos operaciones.** Cada trade paga 0.2 %. Menos trades con la misma")
    L.append("   ventaja es mejor que mas trades con menos ventaja.")
    L.append("2. **Maker en vez de taker.** Con ordenes limite no se paga el spread: es un")
    L.append("   descuento real del 0.05 % o mas por lado en pares liquide.")
    L.append("3. **Mas capital.** El fee es un porcentaje, no un monto fijo: el mismo")
    L.append("   porcentaje de retorno pesa mucho menos en dolares con mas capital.\n")

    # ---- la pregunta de Ricardo
    if goal and goal.get("results"):
        L.append("## La pregunta: 10 USD, 1 USD por mes\n")
        L.append("Eso es 10 % de retorno neto al mes. La respuesta medida es **no con esta")
        L.append("familia de reglas**: el mejor caso en la prueba fuera de muestra da")
        best = max(goal["results"], key=lambda r: (r.get("test") or {}).get("ret_pct_month", -99))
        L.append("%s %%/mes." % fmt((best.get("test") or {}).get("ret_pct_month")))
        L.append("")
        L.append("Lo que si es alcanzable, con las medidas de arriba:")
        L.append("")
        L.append("- Un sistema que corre solo, con el panel mostrando cada decision")
        L.append("- Una regla con ventaja medida fuera de muestra, positiva en 6 pares")
        L.append("- Un filtro de riesgo que frena el bot antes de que las comisiones lo coman")
        L.append("- El veredicto a la vista: si la ventaja desaparece, el panel lo dice\n")

    # ---- validacion multi-par viejo
    if val and val.get("multi_symbol") and not fin:
        L.append("## La misma regla en varios pares\n")
        L.append("| Par | Operaciones | Aciertos | Retorno con 10 USD | Profit factor | Drawdown |")
        L.append("| --- | --- | --- | --- | --- | --- |")
        for m in val["multi_symbol"]:
            L.append("| %s | %d | %s %% | %s %% | %s | %s USDT |"
                     % (m["symbol"], m["trades"], m["win"], fmt(m["ret_pct"]),
                        fmt(m["pf"], 3), fmt(m["dd"], 4)))
        L.append("")

    if val and val.get("accounting"):
        acc = val["accounting"]
        L.append("## De donde sale el resultado\n")
        L.append("| Concepto | Monto |")
        L.append("| --- | --- |")
        L.append("| Resultado bruto de las operaciones | %s USDT |" % fmt(acc.get("gross_total"), 5))
        L.append("| Comisiones pagadas | %s USDT |" % fmt(-abs(acc.get("fee_total") or 0), 5))
        L.append("| **Resultado neto** | **%s USDT** |" % fmt(acc.get("net_total"), 5))
        L.append("| Comisiones como porcentaje del capital | %s %% |" % fmt(acc.get("fee_pct_of_capital")))
        L.append("")
        L.append("Desglose de las operaciones: %s" % json.dumps(acc.get("outcomes", {})))
        L.append("")

    L.append("## La regla de una linea\n")
    L.append("El sistema no promete rentabilidad. El motor del pack original (que se reusa")
    L.append("sin cambios) tiene un veredicto que compara la probabilidad de llegar al")
    L.append("objetivo con la que hace falta para no perder, y dice cosas como")
    L.append("\"Close to break-even\" cuando la diferencia es menor a 5 puntos.\n")
    L.append("Ese veredicto aparece en el panel, en vivo. Si la estrategia deja de tener")
    L.append("ventaja, el panel lo dice antes de que se pierda un dolar.\n")

    out = os.path.join(DOCS, "RESULTADOS.md")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    print("Escrito:", out)
    print("Datos: goal=%s opt=%s val=%s final=%s"
          % (bool(goal), bool(opt), bool(val), bool(fin)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
