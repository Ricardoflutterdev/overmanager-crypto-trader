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
