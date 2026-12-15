# Que se reuso del pack original y que hubo que cambiar

El pack [`day-trader-skill`](https://github.com/jakeschincariol/day-trader-skill)
(Jakeschincariol, MIT) es un sistema de once skills para day trading de acciones de
EE.UU. Este proyecto es su traduccion operativa a Bitcoin y Binance.

La regla que se aplico: **el motor se reusa, la capa de datos y de mercado se
reescribe**. Las funciones puras del repo se importan tal cual; nada del repo
original se edita.

## Funciones puras que se reusan sin tocar

| Del repo original | Que aporta | Donde se usa aca |
| --- | --- | --- |
| `scan.rsi` | RSI de Wilder | Filtro de sobrecompra/sobreventa en el escaner |
| `scan.find_setups` | Los cinco setups: ruptura del maximo de 20 dias, bull flag, recuperacion de la media de 20, sobreventa, rebote de sobreventa | Escaneo diario de pares |
| `exit.compute` | Stop, objetivo, riesgo y el piso de riesgo minimo, todo en aritmetica exacta | Armado del plan de operacion |
| `exit.atr_of` | ATR de Wilder | Stop volatil |
| `tm.build_pool` | El pool de barras de cada sesion pasada, en razas contra el cierre anterior | Time Machine |
| `tm.simulate` | El Monte Carlo: 10.000 replays, semilla fija, ventanas de muestreo | Time Machine |
| `tm.history_replay` | La regla real corrida sobre cada sesion pasada | Backtest historico |
| `tm.verdict`, `tm.lean` | El veredicto y sus umbrales ("moneda al aire", "cerca del equilibrio") | El veredicto del panel |
| `tm.resolve_rule` | La resolucion de la regla de stop para el replay historico | Backtest historico |
| `tm.cents_away` | El redondeo del stop, siempre en contra | Calculo del stop |

## Los cinco cambios que si hubo que hacer

### 1. La sesion: de NYSE al dia UTC

El repo define:

```python
SESSION_BARS = 78    # 9:30 a 16:00 en barras de 5 minutos
OPEN_MIN = 9 * 60 + 30
CLOSE_MIN = 16 * 60
```

Cripto opera 24/7, no tiene apertura ni cierre, ni fines de semana, ni feriados. La
sesion aca es el dia UTC completo: **288 barras de 5 minutos**.

Se hace en tiempo de importacion, sin editar el repo:

```python
tm.SESSION_BARS = 288
tm.OPEN_MIN = 0
tm.CLOSE_MIN = 1440
tm.INTERVAL = 300
```

**Por que importa tanto:** `parse_bars` del repo descarta las barras fuera de la
sesion y `full_sessions` exige que un dia tenga las 78 barras completas. Sin este
cambio, el Time Machine no encuentra ni una sesion completa y se niega a correr.

Efecto lateral bueno: cripto no tiene dias sin operaciones, asi que el pool tiene
mas dias que el de acciones.

### 2. La fuente de datos: de Yahoo Finance a Binance

El repo usa los endpoints no oficiales de Yahoo Finance (`query2`, `query1`) con un
reintento tras un 429. Desde el servidor de Overmanager, Yahoo responde **HTTP 429**
de forma systematic (verificado), asi que la parte de acciones no tiene datos.

`binance_feed.py` reemplaza esa capa:

| Lo que hacia el repo | Lo que hace aca |
| --- | --- |
| `query2.finance.yahoo.com/v8/finance/chart/T` | `api.binance.com/api/v3/klines` |
| `feeds.finance.yahoo.com/rss/2.0/headline` | Sin equivalente en el pack cripto: las noticias de cripto no tienen el mismo formato y el pack las usa solo para el skill de noticias, que no es parte del bot |
| `Alpaca place_stock_order` | `api.binance.com/api/v3/order` con firma HMAC-SHA256 |
| Acciones enteras | Cantidad fraccional redondeada al `stepSize` real del par |

La API publica de Binance no necesita key. La key solo hace falta para la cuenta y
las ordenes.

### 3. El riesgo: cripto no son acciones

El repo bloquea cripto a proposito. En `trader-risk/check.py`:

```python
elif sym and ("/" in sym or not TICKER.match(sym)):
    reasons.append("asset: %s does not look like a US stock or ETF ticker; "
                   "this pack trades stocks and ETFs only" % sym)
```

Aca se reescriben las reglas, conservando la intencion (tres compuertas antes de
cada orden):

| Regla del repo | Version cripto |
| --- | --- |
| Ticker de accion, maximo 5 letras | Par de cripto, validado contra `exchangeInfo` de Binance |
| Acciones enteras obligatorias | Cantidad fraccional, redondeada al `stepSize` del par |
| Regla del dia de la NYSE | Tope de perdida diaria, en USDT |
| Sin horas ni diasRestrictions | La sesion es continua: no hay que saltarse fines de semana ni feriados |
| `max_position_pct` del presupuesto | Igual, mas un tope de notional por orden |
| Sin regla de duplicado para cripto | Se agrega: no se suma posicion al mismo par que ya esta abierto |

Se conservan los nombres y el vocabulario (`PASS`, `BLOCK`, `motivos`, `avisos`),
para que el panel se lea igual que el original.

### 4. El tamano: la unidad minima del par

El repo dimensiona en acciones enteras. En cripto hay que respetar el `stepSize`
que Binance declara por par (por ejemplo, `0.00001000` para BTCUSDT):

```python
qty = (qty // step) * step
```

### 5. El reloj y el formato

- Las barras del repo son timestamps en segundos con el cierre de Yahoo. Las de
  Binance vienen en milisegundos con el tiempo de apertura: se convierten.
- El repo usa `Decimal` para el dinero. `exit.compute` multiplica el objetivo por
  un `Decimal`: si se le pasa un `float` revienta con
  `TypeError: unsupported operand type(s) for *: 'float' and 'decimal.Decimal'`.
  Se pasa `exitmod.D(target_r)`.

## Lo que NO se agarro del repo

- **El skill de noticias**: las RSS de Yahoo no aplican a cripto y no son necesarias
  para el bot.
- **El skill de Congressional/Pelosi**: es de acciones de EE.UU.
- **El skill de analisis de resultados**: los reportes trimestrales de la SEC no
  aplican a cripto.
- **El broker (Alpaca)**: se reescribio para Binance, con las mismas tres
  compuertas: el riesgo tiene que aprobar, tiene que haber un "si" explicito de una
  persona, y el flag de cuenta real tiene que estar puesto.

## La diferencia que hace el repo: el veredicto honesto

Lo mejor que hace el pack original es negarse a ser optimista. `tm.verdict` compara
el porcentaje de veces que llega el objetivo con el porcentaje que hace falta para
no perder, y dice "Close to a coin flip" cuando la diferencia es menor a 5 puntos.

Eso se conserva intacto, y es exactamente lo que hace que este proyecto sea creible:
si la estrategia no tiene ventaja, el panel lo dice.
