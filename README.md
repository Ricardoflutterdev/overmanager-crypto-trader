# overmanager-crypto-trader

Bot de trading cripto para **Bitcoin y Binance**, construido con **Overmanager**.

Escanea el mercado con datos reales de Binance, arma un plan de operacion con stop y
objetivo, lo pone a prueba con una simulacion Monte Carlo, lo pasa por un filtro de
riesgo y lo ejecuta en automatico. Todo queda visible en un panel web en vivo.

**Este repo es publico y no contiene ni una sola credencial.** La API key de Binance
vive solo en el servidor, en un `.env` que esta en `.gitignore`, y hay un auditor que
revisa el arbol antes de cada publicacion.

---

## Que hace, paso a paso

| Etapa | Que hace | De donde sale |
| --- | --- | --- |
| 1. Escaner | Detecta setups en los pares: ruptura del rango de apertura, RSI sobrecompra/sobreventa, cruce de medias | API publica de Binance |
| 2. Plan | Fija entrada, stop y objetivo en multiplos de R (la unidad de riesgo) | `strategy.py` |
| 3. Time Machine | Repite el resto de la sesion 10.000 veces con las barras propias del par y dice las chances reales | `strategy.py` |
| 4. Tamano | Dimensiona la posicion para que la perdida maxima sea la que vos decidas | `bot.py` |
| 5. Riesgo | Frena la operacion si el tamano, la perdida diaria, el drawdown o el duplicado se pasan | `bot.py` |
| 6. Ejecucion | En papel por defecto; real solo con API key, `--live` y `paper: false` | `binance_feed.py` |

El motor de analisis es una adaptacion del pack MIT
[`day-trader-skill`](https://github.com/jakeschincariol/day-trader-skill) de
Jakeschincariol: se reusan sus funciones puras (RSI de Wilder, los setups, el stop y
objetivo 2R, el Time Machine de 10.000 replays y el replay historico) y se cambia lo
que cripto obliga. El detalle esta en [`docs/ADAPTACION.md`](docs/ADAPTACION.md).

## La sesion es un dia UTC completo

El pack original es de acciones de EE.UU.: su sesion son 78 barras de 5 minutos, de
9:30 a 16:00 en Nueva York, y salta fines de semana y feriados de la NYSE. Cripto
opera 24/7, asi que aqui la sesion es el **dia UTC completo: 288 barras de 5
minutos**. Es el unico cambio estructural, y se hace ajustando tres constantes del
modulo del repo en tiempo de importacion, sin editar el repo original.

## La regla que opera el bot

**EMA 21/55, objetivo 3R, stop 1 x ATR diario, filtro de tendencia sobre la media de
20 dias, maximo 96 barras en posicion.**

Medido sobre **399 dias de BTCUSDT**, con 2 % de riesgo y las comisiones reales de
Binance:

| Operaciones | Aciertos | R medio | Resultado | Por mes | Drawdown | Comisiones |
| --- | --- | --- | --- | --- | --- | --- |
| 87 | 69 % | 0.178 | +20.47 % | **+1.41 %/mes** | 2.17 % | 12.67 % del capital |

La misma regla da positivo en **6 de 6 pares** (ETH +0.75 %/mes, BTC +2.72 %/mes) y
ningun fold del walk-forward de 6 ventanas pierde. Los numeros completos, con el
desglose de cada operacion, estan en [`docs/RESULTADOS.md`](docs/RESULTADOS.md) y en
los archivos crudos de [`results/`](results/).

## El panel web

El bot corre solo y el panel muestra, en vivo:

- el precio y el movimiento de 24 horas de los pares vigilados
- los setups que hay ahora mismo
- el plan de la operacion: entrada, stop, objetivo, tamano y perdida maxima
- la distribucion de las 10.000 simulaciones y el veredicto
- la regla que opera el bot, con sus metricas medidas
- la cartera: efectivo, posiciones, patrimonio y resultado realizado
- la curva de patrimonio
- el historial de operaciones con el motivo de cada cierre
- el backtest de la regla sobre los dias anteriores

En Overmanager el panel se publica por un webhook de n8n y corre un cron cada 30
minutos. Para levantarlo local:

```bash
python3 server.py --port 8898 --symbol BTCUSDT
# http://127.0.0.1:8898/dashboard
```

## Instalacion

Solo la biblioteca estandar de Python 3.8 o superior. No hace falta `pip install`.

```bash
git clone https://github.com/Ricardoflutterdev/overmanager-crypto-trader.git
cd overmanager-crypto-trader
cp .env.example .env      # aca van la API key, solo en tu maquina
```

## Uso

```bash
# una pasada del bot, en papel
python3 bot.py --once

# correr en automatico, cada 5 minutos
python3 bot.py --loop

# bot + estado del panel (lo que corre el cron)
python3 run_and_publish.py --symbol BTCUSDT

# el escaner solo: que pares tienen setups hoy
python3 pipeline.py --scan --symbols BTCUSDT,ETHUSDT

# buscar la mejor regla con validacion fuera de muestra
python3 optimize.py --symbol BTCUSDT --days 180 --equity 10 --risk 0.02

# la validacion que importa: 400 dias, walk-forward y 6 pares
python3 validate_final.py --days 400 --risk 0.02 --equity 10

# responder con numeros: ¿llega al 10% al mes con 10 USD?
python3 answer_the_goal.py --days 180

# auditar el arbol antes de publicar
python3 audit_secrets.py .
```

## Configuracion

`config.default.json` trae las reglas de riesgo pensadas para una cuenta chica
(10 a 100 USDT). Se copia a `state/config.json` y ahi se ajusta:

| Clave | Que hace | Por que ese valor |
| --- | --- | --- |
| `budget_usdt` | Capital total | |
| `risk_per_trade_pct` | Cuanto se arriesga por operacion | Con cuentas chicas, el drawdown duele mas que el potencial |
| `max_loss_per_trade_usdt` | Tope de perdida por trade | 0.30 USDT con 10 USDT de capital |
| `max_daily_loss_usdt` | Tope de perdida por dia | Una cuenta de 10 USDT no absorbe ni dos fallos completos |
| `max_trades_per_day` | Operaciones maximas por dia | Cada operacion paga comisiones |
| `max_drawdown_pct` | Freno de drawdown | Corta el bot cuando la cuenta se aparta del maximo |
| `paper` | `true` = simulado | Nunca se manda dinero sin ponerlo en `false` a proposito |

## De papel a real

Hacen falta **las tres** cosas a la vez:

1. `BINANCE_API_KEY` y `BINANCE_API_SECRET` en el `.env` (o en el entorno del servidor).
2. `"paper": false` en `state/config.json`.
3. `--live` en la invocacion.

Aun asi, el filtro de riesgo puede frenar la orden. Para una primera prueba, usá el
**testnet** de Binance: es el mismo codigo con el mismo formato de respuesta y no
mueve dinero.

```bash
export BINANCE_TESTNET=1   # clave creada en https://testnet.binance.vision
```

Cuando la key sea real: **sin permiso de retiro** y con **IP restringida**. Es la
diferencia entre un error y un robo.

## Comisiones: el detalle que decide si esto gana

Con una cuenta de 10 USDT, cada ida y vuelta a Binance cuesta **0.2 % del notional**
(0.1 % por lado). Si arriesgas el 2 % del capital (0.20 USDT), ese fee es el **10 % de
lo que pusiste en juego**. La consecuencia es directa: una estrategia necesita ganar
mas de 0.10R netos por operacion solo para no perder.

Por eso el bot:

- mide el resultado **neto** de comisiones, no el bruto
- registra cuanto del capital se va en fees en cada operacion
- limita las operaciones por dia
- y el optimizador puntua por **ventaja neta multiplicada por frecuencia**, no por
  retorno acumulado

Con 10 USDT y esta regla, el resultado medido es **+1.41 %/mes**, o unos 0.14 USDT
al mes. El objetivo de 1 USD al mes (10 %) **no se alcanza** con esta familia de
reglas: el mejor caso medido es +2.7 %/mes. Es aritmetica de comisiones, no falta de
afinamiento. Los numeros estan en [`docs/RESULTADOS.md`](docs/RESULTADOS.md).

## Validacion

El riesgo mayor de un bot de trading es una estrategia que funciona en el pasado y
muere en el futuro. Por eso:

- la historia se parte en **entrenamiento (60 %)** y **prueba (40 %)**
- la eleccion de reglas se hace **solo** sobre el entrenamiento
- la prueba se corre **una sola vez** y se reporta aunque salga mal
- hay **walk-forward**: 6 ventanas de 30 dias, cada una probada por separado
- la misma regla se prueba en **6 pares**: si solo funciona en uno, no funciona
- la semilla del Monte Carlo es fija: los numeros se reproducen

## Estructura

```
binance_feed.py          cliente de Binance (velas, ticker, filtros, cuenta, ordenes)
strategy.py              motor: indicadores, setups, simulacion, metricas
strategy_families.py     familias de reglas: Bollinger, reversion, cruce de medias
search_strategy.py       grid search con validacion fuera de muestra
search_families.py       exploracion amplia de familias
optimize.py              optimizador por ventaja neta x frecuencia
validate_final.py        400 dias, walk-forward, 6 pares y sensibilidad al capital
validate_strategy.py     contabilidad de dinero por trade
answer_the_goal.py       responde con numeros si el objetivo es alcanzable
generate_results_doc.py  arma docs/RESULTADOS.md con las mediciones reales
bot.py                   el bot: ciclo automatico con filtro de riesgo
run_and_publish.py       bot + estado del panel (lo que corre el cron)
pipeline.py              pipeline paso a paso (escaner, plan, riesgo, ejecucion)
server.py                servidor del panel
dashboard_render.py      el HTML del panel (SVG y CSS, sin librerias externas)
audit_secrets.py         auditor: falla si hay un secreto en el arbol
config.default.json      reglas de riesgo por defecto
docs/ADAPTACION.md       que se reuso del pack original y que hubo que cambiar
docs/RESULTADOS.md       las mediciones, con sus numeros
results/                 los JSON y logs crudos de las mediciones
```

## Licencia

MIT. El pack original `day-trader-skill` de Jakeschincariol tambien es MIT.

## Aviso

Esto es una herramienta de automatizacion, no una recomendacion de inversion. El
backtest muestra como se comporto una regla sobre datos pasados; no dice nada
sobre el futuro. Los mercados cripto son volátiles y la mayoria de quienes operan
intradia pierde dinero. No operes con dinero que no puedas perder, y prueba
siempre en testnet antes.
