# overmanager-crypto-trader

Bot de trading cripto para **Bitcoin y Binance**, construido con **Overmanager**.

Escanea el mercado con datos reales de Binance, arma un plan de operación con stop y
objetivo, lo pone a prueba con una simulación Monte Carlo, lo pasa por un filtro de
riesgo y lo ejecuta en automático. Todo queda visible en un panel web en vivo.

**Este repo es público y no contiene ni una sola credencial.** La API key de Binance
vive solo en el servidor, en un `.env` que está en `.gitignore`, y hay un auditor que
revisa el árbol antes de cada publicación.

Panel en vivo (URL oficial): 
<https://n8n.207-180-234-18.sslip.io/webhook/panel-9Ct-CskGA7LEp79FmPG2F_03>

El frontend del panel es **Astro** (SSR): el HTML se arma en el servidor con el estado
real del bot, así que el navegador no recibe ninguna credencial ni la dirección del
servidor. El código del frontend está en [`frontend/`](frontend/) y el build estático
publicable está en [`frontend/dist-static/`](frontend/dist-static/).

---

# ⚠️ AVISO — AVISO LEGAL Y EXENCIÓN DE RESPONSABILIDAD

**LEA ESTE APARTADO ANTES DE USAR, COPIAR, EJECUTAR O DIFUNDIR ESTE PROYECTO.**

## 1. Fines exclusivamente académicos

Este repositorio, el bot que contiene, el panel web que lo acompaña y **todo el
material asociado** (código, documentación, datos, gráficos, capturas, backtests,
simulaciones, resultados medidos y cualquier otra cosa publicada aquí) se crean y
se publican **exclusivamente con fines académicos, educativos, de investigación y
de demostración técnica**.

El material **NO es, y en ningún momento debe interpretarse como**:

- una recomendación de inversión, ni de compra, venta o tenencia de ningún activo,
  instrumento financiero, criptomoneda, token, par o derivado;
- una oferta, promesa, invitación, sugerencia ni contrato de servicios de
  inversión, gestión de cartera, asesoría financiera o intermediación;
- consejo financiero, fiscal, legal, contable o tributario;
- una garantía de rentabilidad, de resultados, de retorno ni de ausencia de pérdida;
- una solicitud, oferta ni promoción de ningún producto o servicio financiero;
- una sustitutiva del consejo de un asesor financiero, legal o fiscal habilitado;
- una oferta dirigida a menores de edad ni a personas en situación de
  vulnerabilidad económica.

## 2. Riesgo: la pérdida de dinero es un resultado posible

Operar con dinero real puede generar **pérdidas económicas**. Quien use este
software para hacerlo:

- **asume**, por sí mismo y **bajo su absoluta y completa responsabilidad**, el
  riesgo total e íntegro de la operación, incluida la **pérdida total (100 %)**
  del capital invertido;
- acepta que puede incurrir en **pérdidas totales o parciales** por causas que
  incluyen, sin limitarse a ellas: mercado adverso, gap de precio, slippage,
  liquidez insuficiente, halting del par, cambios regulatorios, cortes de servicio,
  interrupciones de red, errores de código, errores de configuración, errores de la
  bolsa, fallos de la API, latencia, pérdida o duplicación de órdenes, rebalanceos
  forzados, comisiones e impuestos, decisiones de terceros y, en general,
  **cualquier** causa conocida o desconocida;
- reconoce que **ningún resultado favorable pasado, simulación, backtest, curva o
  métrica mostrada predice, garantiza ni implica resultado futuro alguno**;
- reconoce que las simulaciones Monte Carlo, los walk-forward, las métricas de R,
  el win rate, el drawdown y cualquier otro indicador de este proyecto **miden el
  pasado y el modelo, nunca el futuro**.

## 3. Modo papel: por defecto no se envía ninguna orden real

**El sistema opera por defecto en MODO PAPEL.** En este modo **ninguna orden real
se envía a Binance ni a ninguna otra bolsa**: las operaciones son sintéticas y se
calculan localmente.

Para que una orden **real** llegue a la bolsa se necesitan, **de forma conjunta y
todas**: una API key válida, `paper: false` y la aprobación explícita del filtro de
riesgo. **Ninguna cifra de este panel proviene de una cuenta con fondos reales**, y
el propio panel lo advierte de forma visible.

**AVISO ESPECÍFICO SOBRE EL MODO REAL:** si usted activa el modo real, el sistema
puede enviar órdenes reales a la bolsa, con su propia API key y su propio capital,
y **por tanto puede generar pérdidas económicas reales y directas**.

## 4. Exención total de responsabilidad

Al usar, copiar, ejecutar, auditar, estudiar o difundir este proyecto (total o
parcialmente, con o sin modificaciones) usted **reconoce, acepta y agrees** de
forma **voluntaria, informada, expresa e incondicional** que:

1. **Asume bajo su absoluta, completa, exclusiva e incondicional responsabilidad
   (sin límite en el monto, sin límite en el número de operaciones, sin límite en
   el tiempo y sin límite en el tipo de daño) la totalidad de las consecuencias
   económicas, jurídicas, fiscales, administrativas y reputacionales** que se
   deriven de cualquier uso del material, incluido el uso real con fondos reales.
2. **Exonera, libera y exonera de nuevo** (de forma total, absoluta, inequívoca,
   irrevocable e incondicional) a los autores, mantenedores, contribuidores,
   licenciadores, editores, operadores de la plataforma y a cualquier persona o
   entidad que haya participado en la creación, publicación, alojamiento o
   difusión de este proyecto, de **toda y cualquier reclamación, demanda, acción,
   demanda judicial o extrajudicial, pérdida, daño, costo, gasto, cargo, multa,
   sanción, impuesto, penalización o responsabilidad** de cualquier naturaleza,
   con independencia de su monto, origen o duración, derive del uso del material
   o del uso real con dinero real.
3. **Reconoce** que los autores, mantenedores y licenciadores **no han compuesto,
   no diseñado, no instalado, no probado, no auditado y no aprobado** la
   configuración de las operaciones reales de ningún usuario, y que **el usuario es
   el único responsable de la configuración, de las claves, de los límites de
   riesgo y de cada orden que sale de su servidor**.
4. **Reconoce** que el software se entrega **tal cual**, sin garantía de
   funcionamiento, sin garantía de ausencia de errores y sin que exista ningún
   compromiso de soporte, mantenimiento, corrección, actualización o
   disponibilidad.
5. **Renuncia** a reclamar por cualquier defecto, error, omisión, indisponibilidad
   o rendimiento deficiente del material o de la plataforma que lo aloja.

## 5. Riesgo de la bolsa y del mercado

Binance y cualquier otra bolsa son entidades independientes de este proyecto. Sus
servicios, sus precios, su disponibilidad, sus políticas y sus decisiones pueden
cambiar en cualquier momento y sin aviso. **Este proyecto no tiene relación,
vínculo, representación ni control alguno sobre Binance, sobre cualquier otra bolsa
o sobre los mercados que se analizan.**

## 6. Nada de esto es una auditoría ni una garantía

Los resultados publicados (rentabilidad, número de operaciones, tasa de acierto, R
medio, drawdown, comisiones, comparaciones entre pares y entre ventanas de
walk-forward) son **mediciones sobre datos históricos y sobre un modelo**. No
constituyen una auditoría de terceros, no han sido revisados por un auditor
independiente y **no ofrecen ninguna garantía de que los resultados se repitan**.

## 7. Obligación del usuario

El usuario es el **único responsable** de:

- decidir si usa el material y en qué condiciones;
- cumplir con las **normas, las leyes y los reglamentos** que le apliquen en su
  país, incluyendo, sin limitarse a ello, las relativas a mercados de activos
  digitales, fiscalidad, lavado de activos y protección de datos;
- mantener sus claves **en su servidor y fuera de este repositorio**;
- mantener el sistema en **modo papel** mientras no haya evaluado, por su cuenta,
  el riesgo asumido;
- verificar de forma independiente cualquier dato que tome de este material.

## 8. Aclaraciones

Cualquier duda sobre el alcance de este aviso debe consultarse con un profesional
independiente del área legal o financiera de la jurisdicción del usuario. **La
lectura del código fuente, la ejecución del bot o la publicación de resultados no
constituyen asesoramiento profesional de ningún tipo.**

---

*Este aviso es parte integral del proyecto y debe conservarse en cualquier copia,
traducción, resumen, captura de pantalla, reprint, fork o republicación del
material, total o parcial.*

---

## Qué hace, paso a paso

| Etapa | Qué hace | De dónde sale |
| --- | --- | --- |
| 1. Escáner | Detecta setups en los pares: ruptura del rango de apertura, RSI sobrecompra/sobreventa, cruce de medias | API pública de Binance |
| 2. Plan | Fija entrada, stop y objetivo en múltiplos de R (la unidad de riesgo) | `strategy.py` |
| 3. Time Machine | Repite el resto de la sesión 10.000 veces con las barras propias del par y dice las chances reales | `strategy.py` |
| 4. Tamaño | Dimensiona la posición para que la pérdida máxima sea la que vos decidas | `bot.py` |
| 5. Riesgo | Frena la operación si el tamaño, la pérdida diaria, el drawdown o el duplicado se pasan | `bot.py` |
| 6. Ejecución | En papel por defecto; real solo con API key, `--live` y `paper: false` | `binance_feed.py` |

El motor de análisis es una adaptación del pack MIT
[`day-trader-skill`](https://github.com/jakeschincariol/day-trader-skill) de
Jakeschincariol: se reusan sus funciones puras (RSI de Wilder, los setups, el stop y
objetivo 2R, el Time Machine de 10.000 replays y el replay histórico) y se cambia lo
que cripto obliga. El detalle está en [`docs/ADAPTACION.md`](docs/ADAPTACION.md).

## La sesión es un día UTC completo

El pack original es de acciones de EE.UU.: su sesión son 78 barras de 5 minutos, de
9:30 a 16:00 en Nueva York, y salta fines de semana y feriados de la NYSE. Cripto
opera 24/7, así que aquí la sesión es el **día UTC completo: 288 barras de 5
minutos**. Es el único cambio estructural, y se hace ajustando tres constantes del
módulo del repo en tiempo de importación, sin editar el repo original.

## La regla que opera el bot

**EMA 21/55, objetivo 3R, stop 1× ATR diario, filtro de tendencia sobre la media de
20 días, máximo 96 barras en posición.**

Medido sobre **399 días de BTC/USDT**, con 2 % de riesgo y las comisiones reales de
Binance:

| Operaciones | Aciertos | R medio | Resultado | Por mes | Drawdown | Comisiones |
| --- | --- | --- | --- | --- | --- | --- |
| 87 | 69 % | 0.178 | +20.47 % | **+1.41 %/mes** | 2.17 % | 12.67 % del capital |

La misma regla da positivo en **6 de 6 pares** y ningún fold del walk-forward de 6
ventanas pierde. Los números completos, con el desglose de cada operación, están en
[`docs/RESULTADOS.md`](docs/RESULTADOS.md) y en los archivos crudos de
[`results/`](results/).

### El límite honesto

Con 10 USDT, el resultado medido es **+1.41 %/mes**, o unos **0.14 USDT al mes**. El
objetivo de 1 USD al mes (10 %) **no se alcanza** con esta familia de reglas: el mejor
caso medido es +2.7 %/mes.

Es aritmética de comisiones, no falta de afinamiento. Cada ida y vuelta a Binance
cuesta **0.2 % del notional**; con 2 % de riesgo, ese fee es el **10 % de lo que
pusiste en juego**, así que una estrategia necesita ganar más de 0.10R netos por
operación solo para no perder.

El porcentaje de retorno no depende del capital — el fee es un porcentaje, no un monto
fijo — pero los dólares sí escalan: con 100 USDT el mismo 1.49 %/mes son 1.49 USDT al
mes. Está medido y está en [`docs/RESULTADOS.md`](docs/RESULTADOS.md).

## El panel web

El bot corre solo y el panel muestra, en vivo:

- el precio y el movimiento de 24 horas de los pares vigilados
- los setups que hay ahora mismo
- el plan de la operación: entrada, stop, objetivo, tamaño y pérdida máxima
- la distribución de las 10.000 simulaciones y el veredicto
- la regla que opera el bot, con sus métricas medidas
- la cartera: efectivo, posiciones, patrimonio y resultado realizado
- la curva de patrimonio
- el historial de operaciones con el motivo de cada cierre
- el backtest de la regla sobre los días anteriores

Para levantarlo local:

```bash
python3 server.py --port 8898 --symbol BTCUSDT
# http://127.0.0.1:8898/dashboard
```

## Instalación

Solo la biblioteca estándar de Python 3.8 o superior. No hace falta `pip install`.

```bash
git clone https://github.com/Ricardoflutterdev/overmanager-crypto-trader.git
cd overmanager-crypto-trader
cp .env.example .env      # acá van la API key, solo en tu máquina
```

## Uso

```bash
# una pasada del bot, en papel
python3 bot.py --once

# correr en automático, cada 5 minutos
python3 bot.py --loop

# bot + estado del panel (lo que corre el cron)
python3 run_and_publish.py --symbol BTCUSDT

# el escáner solo: qué pares tienen setups hoy
python3 pipeline.py --scan --symbols BTCUSDT,ETHUSDT

# buscar la mejor regla con validación fuera de muestra
python3 optimize.py --symbol BTCUSDT --days 180 --equity 10 --risk 0.02

# la validación que importa: 400 días, walk-forward y 6 pares
python3 validate_final.py --days 400 --risk 0.02 --equity 10

# responder con números: ¿llega al 10 % al mes con 10 USD?
python3 answer_the_goal.py --days 180

# auditar el árbol antes de publicar
python3 audit_secrets.py .
```

## Configuración

`config.default.json` trae las reglas de riesgo pensadas para una cuenta chica
(10 a 100 USDT). Se copia a `state/config.json` y ahí se ajusta:

| Clave | Qué hace | Por qué ese valor |
| --- | --- | --- |
| `budget_usdt` | Capital total | |
| `risk_per_trade_pct` | Cuánto se arriesga por operación | Con cuentas chicas, el drawdown duele más que el potencial |
| `max_loss_per_trade_usdt` | Tope de pérdida por trade | 0.30 USDT con 10 USDT de capital |
| `max_daily_loss_usdt` | Tope de pérdida por día | Una cuenta de 10 USDT no absorbe ni dos fallos completos |
| `max_trades_per_day` | Operaciones máximas por día | Cada operación paga comisiones |
| `max_drawdown_pct` | Freno de drawdown | Corta el bot cuando la cuenta se aparta del máximo |
| `paper` | `true` = simulado | Nunca se manda dinero sin ponerlo en `false` a propósito |

## De papel a real

Hacen falta **las tres** cosas a la vez:

1. `BINANCE_API_KEY` y `BINANCE_API_SECRET` en el `.env` (o en el entorno del servidor).
2. `"paper": false` en `state/config.json`.
3. `--live` en la invocación.

Aun así, el filtro de riesgo puede frenar la orden. Para una primera prueba, usá el
**testnet** de Binance: es el mismo código con el mismo formato de respuesta y no
mueve dinero.

```bash
export BINANCE_TESTNET=1   # clave creada en https://testnet.binance.vision
```

Cuando la key sea real: **sin permiso de retiro** y con **IP restringida**. Es la
diferencia entre un error y un robo.

## Seguridad

El repositorio es público, así que la ausencia de credenciales es una condición de
publicación, no una buena práctica opcional.

- `.gitignore` bloquea `.env`, `*.pem`, `*.key`, `credentials.json`,
  `service-account*.json` y todo `state/`.
- `audit_secrets.py` corre **antes de cada push** y falla si encuentra 12 patrones:
  keys de Binance, tokens de GitHub, OpenAI, AWS, JWTs, claves privadas, passwords en
  URLs, tokens de Slack, y archivos con nombre sospechoso.
- La plantilla `.env.example` tiene los valores vacíos a propósito.
- El `.env` real nunca se versiona: vive solo en el servidor.

```bash
python3 audit_secrets.py .     # salida esperada: "Sin secretos encontrados."
```

## Validación

El riesgo mayor de un bot de trading es una estrategia que funciona en el pasado y
muere en el futuro. Por eso:

- la historia se parte en **entrenamiento (60 %)** y **prueba (40 %)**
- la elección de reglas se hace **solo** sobre el entrenamiento
- la prueba se corre **una sola vez** y se reporta aunque salga mal
- hay **walk-forward**: 6 ventanas de 30 días, cada una probada por separado
- la misma regla se prueba en **6 pares**: si solo funciona en uno, no funciona
- la semilla del Monte Carlo es fija: los números se reproducen

## Estructura

```
binance_feed.py          cliente de Binance (velas, ticker, filtros, cuenta, órdenes)
strategy.py              motor: indicadores, setups, simulación, métricas
strategy_families.py     familias de reglas: Bollinger, reversión, cruce de medias
search_strategy.py       grid search con validación fuera de muestra
search_families.py       exploración amplia de familias
optimize.py              optimizador por ventaja neta x frecuencia
validate_final.py        400 días, walk-forward, 6 pares y sensibilidad al capital
validate_strategy.py     contabilidad de dinero por trade
answer_the_goal.py       responde con números si el objetivo es alcanzable
generate_results_doc.py  arma docs/RESULTADOS.md con las mediciones reales
bot.py                   el bot: ciclo automático con filtro de riesgo
run_and_publish.py       bot + estado del panel (lo que corre el cron)
pipeline.py              pipeline paso a paso (escáner, plan, riesgo, ejecución)
server.py                servidor del panel
dashboard_render.py      el HTML del panel (SVG y CSS, sin librerías externas)
audit_secrets.py         auditor: falla si hay un secreto en el árbol
config.default.json      reglas de riesgo por defecto
docs/ADAPTACION.md       qué se reusó del pack original y qué hubo que cambiar
docs/RESULTADOS.md       las mediciones, con sus números
results/                 los JSON y logs crudos de las mediciones
frontend/                el panel en Astro (SSR) con su sistema visual
frontend/src/components/ las secciones del panel: pipeline, plan, Monte Carlo, regla…
frontend/src/styles/     los tokens del sistema visual (base cálida, acento ámbar)
                         y `fonts-inline.css`: las tipografías como data URI
frontend/src/lib/        carga del estado real y formateo con convención LatAm
frontend/src/middleware.ts cabeceras de seguridad (CSP estricta, sin CDN)
frontend/dist-static/    build estático publicable en cualquier servidor web
```

## El panel: Astro, sin CDN y sin fugas

El frontend es una app **Astro en modo SSR**. Decisiones de diseño y de seguridad:

- **El HTML se arma en el servidor** con el estado real del bot, de modo que el
  navegador nunca ve la dirección del servidor, ni la API key, ni el estado interno.
- **Un solo archivo, cero peticiones extra**: el CSS y las tipografías (Inter y
  JetBrains Mono) van embebidos en el propio HTML —las fuentes como data URI en
  base64—, así que el navegador hace **una** petición y no depende de rutas de
  assets. Esto es lo que permite publicarlo detrás de un proxy o de un webhook
  que no sirve `/assets` ni `/fonts`.
- **Cero dependencias externas en tiempo de ejecución**: no hay ni una petición
  a un CDN ni a un tercero. La CSP es estricta: `default-src 'self'` con
  `font-src 'self' data:` para los data URI de las fuentes.
- **Sistema visual propio**: base oscura cálida (`#0F0E0C`), un único acento ámbar
  (`#E8A33D`), verde salija para lo positivo y terracota para lo negativo. Cifras en
  monoespaciada con separador de miles y coma decimal.
- **Responsive real** en cinco franjas (≥1280, 1024-1279, 768-1023, 480-767, <480). En
  móvil las tablas de más de cuatro columnas se convierten en tarjetas apiladas.
- **Estados no felices explícitos**: si no hay operaciones, si no hay curva de
  patrimonio o si no hay historial, el panel lo dice; nunca rellena con ceros falsos.
- **Cabeceras de seguridad** en `middleware.ts`: CSP, `X-Frame-Options: DENY`,
  `nosniff`, `Referrer-Policy: no-referrer` y `Permissions-Policy`.

Para levantarlo local:

```bash
cd frontend
npm install
BOT_STATE_URL=http://127.0.0.1:8898/api/state npm run build
BOT_STATE_URL=http://127.0.0.1:8898/api/state PORT=8899 npm start
# http://127.0.0.1:8899/traiding-bot.html
```

Para publicarlo en un vhost estático, `frontend/dist-static/` ya trae el HTML
prerenderizado (con el CSS y las fuentes embebidos), más un `nginx-snippet.conf`
y los pasos para Hestia. No hacen falta rutas de assets: el HTML se sirve solo.

### Publicarlo detrás de un webhook (n8n)

El panel se puede exponer con un webhook de n8n que llame al servidor Astro y
responda con el HTML. Como el HTML es autocontenido, funciona detrás de un
proxy cualquiera:

```
Webhook (GET, responseMode=responseNode)
  -> HTTP Request  GET  http://<contenedor>:8899/traiding-bot.html
  -> Respond to Webhook (text/html)
```

Dos detalles que importan:

- El nodo Webhook **debe** llevar `"responseMode": "responseNode"`, si no n8n
  devuelve los datos crudos de la entrada en vez del HTML procesado.
- Conviene usar una **ruta con token aleatorio** en lugar de un nombre legible:
  una ruta tipo `panel-<token>` no se puede enumerar con un diccionario.

```bash
# generar un token y una ruta
python3 -c "import secrets; print('panel-' + secrets.token_urlsafe(18))"
```

Y en el nodo Respond to Webhook, las cabeceras de seguridad:

```
Content-Type: text/html; charset=utf-8
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'
```

> Nota: `font-src` necesita `data:` porque las fuentes van embebidas como data
> URI. Si la CSP se queda en `font-src 'self'`, el navegador descarta las
> tipografías y el panel se ve con la pila de sistema.

## Licencia

MIT. El pack original `day-trader-skill` de Jakeschincariol también es MIT.

## Aviso

Esto es una herramienta de automatización, no una recomendación de inversión. El
backtest muestra cómo se comportó una regla sobre datos pasados; no dice nada sobre
el futuro. Los mercados cripto son volátiles y la mayoría de quienes operan intradía
pierde dinero. No operes con dinero que no puedas perder, y prueba siempre en testnet
antes.
