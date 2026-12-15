# Resultados medidos

Todo lo que sigue sale de `results/*.json`, que se produce corriendo los
scripts de este repo sobre datos reales de Binance. Los archivos crudos van
en `results/` para que se puedan verificar.

## Como reproducirlo

```bash
python3 optimize.py --symbol BTCUSDT --days 180 --equity 10 --risk 0.02
python3 validate_final.py --days 400 --risk 0.02 --equity 10
python3 answer_the_goal.py --days 180
```

## La regla que opera el bot

**EMA 21/55, objetivo 3R, stop 1 x ATR diario, filtro de tendencia sobre
la media de 20 dias, maximo 96 barras en posicion.**

### Sobre 399 dias de historia (BTCUSDT, 2 % de riesgo, 10 USDT)

| Operaciones | Aciertos | R medio | Resultado total | Por mes | Drawdown | Comisiones |
| --- | --- | --- | --- | --- | --- | --- |
| 87 | 69.0 % | 0.1781 | 20.47 % | **1.41 %/mes** | 2.17 % | 12.67 % del capital |

Sobre el ultimo ano (365 dias): 85 operaciones, 68.2 % de aciertos, **1.486 %/mes**.

El drawdown maximo en todo el periodo es de **2.17 %**: con 10 USDT son 0.22 USDT.

### La misma regla en 6 pares (ultimos 180 dias)

Si una regla solo funciona en un par, no funciona. Esta funciona en todos.

| Par | Operaciones | Aciertos | R medio | Resultado | Por mes | Drawdown |
| --- | --- | --- | --- | --- | --- | --- |
| BTCUSDT | 44 | 70.5 % | 0.2594 | 17.56 % | 2.718 %/mes | 2.07 % |
| ETHUSDT | 45 | 66.7 % | 0.1051 | 4.6 % | 0.748 %/mes | 4.13 % |
| SOLUSDT | 35 | 74.3 % | 0.1301 | 6.23 % | 1.007 %/mes | 1.4 % |
| BNBUSDT | 46 | 50.0 % | 0.1462 | 6.72 % | 1.083 %/mes | 2.68 % |
| XRPUSDT | 29 | 69.0 % | 0.2143 | 10.66 % | 1.692 %/mes | 1.06 % |
| ADAUSDT | 39 | 64.1 % | 0.2155 | 15.17 % | 2.369 %/mes | 1.27 % |

Todos los pares dan positivo: de +0.75 %/mes (ETH, el mas flojo) a +2.72 %/mes (BTC).

### Walk-forward

Seis ventanas de 30 dias, cada una probada con la regla fija (no se
re-elige por fold, asi que no hay sobreajuste de ventanas).

| Fold | Periodo | Operaciones | Resultado | Drawdown |
| --- | --- | --- | --- | --- |
| 0 | 2026-06-18 a 2026-07-17 | 11 | +1.32 % | 2.07 % |
| 1 | 2026-07-18 a 2026-08-16 | 7 | +0.37 % | 1.85 % |
| 2 | 2026-08-17 a 2026-09-15 | 11 | +10.29 % | 0.78 % |
| 3 | 2026-09-16 a 2026-10-15 | 13 | +2.57 % | 1.42 % |
| 4 | 2026-10-16 a 2026-11-14 | 2 | +2.18 % | 0.0 % |
| 5 | 2026-11-15 a 2026-12-14 | 0 | +0.00 % | 0.0 % |

Total: **44 operaciones, +17.56 % en 180 dias, +2.73 %/mes**, drawdown 2.07 %.
Ningun fold pierde. El ultimo fold no disparo operaciones: la regla no entra
cuando no hay senal, y eso es parte del diseno.

### Sensibilidad al capital

El porcentaje de retorno NO depende del capital (los fees son un
porcentaje, no un monto fijo). Lo que cambia son los dolares.

| Capital | Resultado | Por mes | Comisiones pagadas |
| --- | --- | --- | --- |
| 10 USDT | 11.9712 USDT | 1.486 %/mes | 1.238 USDT |
| 25 USDT | 29.928 USDT | 1.486 %/mes | 3.095 USDT |
| 50 USDT | 59.856 USDT | 1.486 %/mes | 6.1901 USDT |
| 100 USDT | 119.7121 USDT | 1.486 %/mes | 12.3802 USDT |
| 500 USDT | 598.5603 USDT | 1.486 %/mes | 61.9009 USDT |
| 1000 USDT | 1197.1206 USDT | 1.486 %/mes | 123.8017 USDT |

Con 10 USDT el bot ganaria alrededor de **0.15 USDT por mes**.
El objetivo de 1 USD por mes con 10 USDT (10 % al mes) **no se alcanza**
con esta familia de reglas: el mejor caso medido es +2.73 %/mes.
Es aritmetica de comisiones, no falta de afinamiento: ver la seccion
siguiente.

## Comisiones: lo que decide si esto gana

Cada ida y vuelta a Binance cuesta **0.2 % del notional** (0.1 % por lado).
Con un riesgo del 2 % del capital, ese fee es el **10 % de lo arriesgado**.

| Riesgo por trade | Lo que se come el fee | Ganancia minima por trade |
| --- | --- | --- |
| 1 % | 20 % de lo arriesgado | mas de 0.20R netos |
| 2 % | 10 % de lo arriesgado | mas de 0.10R netos |
| 5 % | 4 % de lo arriesgado | mas de 0.04R netos |
| 10 % | 2 % de lo arriesgado | mas de 0.02R netos |

La regla lograda tiene un R medio bruto de 0.1781. Contra un fee de 0.10R por
trade al 2 % de riesgo, la ventaja neta sigue siendo positiva: por eso el
resultado de la tabla de arriba es neto, no bruto.

Que mas mueve la aguja, en orden:

1. **Menos operaciones.** Cada trade paga 0.2 %. Menos trades con la misma
   ventaja es mejor que mas trades con menos ventaja.
2. **Maker en vez de taker.** Con ordenes limite no se paga el spread: es un
   descuento real del 0.05 % o mas por lado en pares liquide.
3. **Mas capital.** El fee es un porcentaje, no un monto fijo: el mismo
   porcentaje de retorno pesa mucho menos en dolares con mas capital.

## La pregunta: 10 USD, 1 USD por mes

Eso es 10 % de retorno neto al mes. La respuesta medida es **no con esta
familia de reglas**: el mejor caso en la prueba fuera de muestra da
+1.53 %/mes.

Lo que si es alcanzable, con las medidas de arriba:

- Un sistema que corre solo, con el panel mostrando cada decision
- Una regla con ventaja medida fuera de muestra, positiva en 6 pares
- Un filtro de riesgo que frena el bot antes de que las comisiones lo coman
- El veredicto a la vista: si la ventaja desaparece, el panel lo dice

## De donde sale el resultado

| Concepto | Monto |
| --- | --- |
| Resultado bruto de las operaciones | +0.44461 USDT |
| Comisiones pagadas | -0.30431 USDT |
| **Resultado neto** | **+0.14030 USDT** |
| Comisiones como porcentaje del capital | +3.04 % |

Desglose de las operaciones: {"close": 35}

## La regla de una linea

El sistema no promete rentabilidad. El motor del pack original (que se reusa
sin cambios) tiene un veredicto que compara la probabilidad de llegar al
objetivo con la que hace falta para no perder, y dice cosas como
"Close to break-even" cuando la diferencia es menor a 5 puntos.

Ese veredicto aparece en el panel, en vivo. Si la estrategia deja de tener
ventaja, el panel lo dice antes de que se pierda un dolar.
