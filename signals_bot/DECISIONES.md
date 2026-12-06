# Decisiones, hallazgos y contexto del usuario (historial completo)

Este archivo NO se carga automáticamente en cada mensaje (para ahorrar tokens). Léelo solo si necesitas el detalle de una decisión.


# Informe de inversiones al abrir el chat

Este espacio de trabajo contiene `signals_bot/`, un analizador de señales de largo plazo para un inversionista en Colombia. Datos del usuario: `signals_bot/portfolio.json` (posiciones, aporte mensual en COP, porcentajes objetivo), tasas colombianas en `signals_bot/rates.json`, calendario en `signals_bot/events.json`. No hay tareas automáticas: todo se ejecuta cuando el usuario abre el chat. Telegram y launchd están desactivados en `signals_bot/legacy/`.

## Al recibir el primer mensaje de cada chat nuevo
1. Actualiza `rates.json` con una búsqueda web rápida (tasa Banco de la República, inflación DANE, DTF, mejores CDT a 180 y 360 días, cuenta remunerada, TES a 10 años). Cambia solo los valores que encuentres con fuente y actualiza `actualizado` y `fuentes`.
2. Ejecuta `signals_bot/.venv/bin/python signals_bot/main.py` (1-2 minutos; sin workflows).
3. Ejecuta `signals_bot/.venv/bin/python signals_bot/main.py --news` y lee los titulares de sus posiciones. Resume solo lo relevante (catalizadores reales) y di si cambia o no la lectura técnica.
4. Busca en la web novedades de la Fed/FOMC y, para cripto, el MVRV de BTC/ETH si encuentras una fuente fiable (la descarga automática on-chain falla por certificado SSL; no desactives la verificación SSL).
5. Presenta en español, claro y breve: Fed y tasas en Colombia, portafolio y concentración, señales de sus posiciones, dónde meter el aporte del mes (con montos en COP y en USD) y alertas. Después atiende lo que pidió.

## Cuando pregunte "¿dónde meto el dinero?"
Usa la sección "DÓNDE METER" del informe. Si cambia el aporte del mes, edita `monthly_budget_cop` en `portfolio.json`. Si el usuario da nuevos valores o actualiza posiciones, guárdalos en `portfolio.json`. Pregunta lo que falte: valor de su S&P 500 (VOO) y qué son los COP 15 millones (CDT, fondos, acciones, efectivo).

## Comandos
- Activo puntual: `... main.py --detail TICKER`
- Revisar si las señales pasadas acertaron (el registro está en `signals_log.csv`): `... main.py --review`
- Backtests: `backtest.py` (costos e impuestos, crisis), `dca_test.py` (aportes periódicos), `research2.py` (salida parcial, efectivo con rendimiento, reglas alternativas), `fed_test.py`.

## Hallazgos que debes respetar al aconsejar
- Cripto: la salida total con la regla SMA200 ±3% fue lo mejor (reduce caída máxima). En acciones/ETFs de EE.UU. y Colombia: reducir a la mitad rindió más que salir del todo. Para acciones colombianas sueltas ninguna regla probada superó a comprar y mantener; para exposición local preferir el ETF ICOLCAP.CL.
- Aportes periódicos: filtrar los aportes por tendencia no mejoró el rendimiento; el ajuste por "clima desfavorable" hacia renta fija es una decisión de prudencia, no validada por rendimiento. Dilo.
- La señal de la Fed solo es contexto (poco poder predictivo desde 1976).
- Los impuestos del backtest son supuestos (15% o 35%); las notas tributarias son un resumen, no asesoría: recomienda confirmar con un contador.
- Siempre recuerda que es una guía técnica, no asesoría financiera.

## Decisiones del usuario (29-nov-2026), respétalas en el informe
- Perfil arriesgado: cripto 25% / S&P 500 35% / bolsa Colombia 20% (sus fondos de bolsa + ETF COLCAP) / diversificadores 5% / renta fija 15% (`targets` en portfolio.json). Tiene fondo de emergencia aparte. Acepta caídas grandes.
- Cripto: no vender ni añadir por ahora; vender cada posición solo cuando recupere su precio promedio de compra (BTC US$90,000; ETH US$2,500; SOL US$100; HYPE US$80, en portfolio.json). La regla técnica dice SALIR; se menciona una vez de forma breve, sin insistir. Informa si alguna posición se acerca a su precio de recuperación.
- No evaluar costos ni fechas de compra para impuestos.

## Objetivo: maximizar ganancias, sin ventas por calendario (decidido 29-nov-2026)
- El usuario NO quiere razones de calendario ni liquidez en una fecha: no propongas salida gradual ni vender "por fecha". El plan de horizonte 2027-2028 fue descartado y `horizon.py` queda sin uso (no hay clave `horizon` en portfolio.json).
- Toda venta se justifica por rentabilidad esperada (evidencia de pruebas), no por fechas. En acciones/ETFs la regla de tendencia rindió menos que comprar y mantener; en cripto rindió más. El reparto de aportes no se ajusta por clima de mercado (no mejoró el rendimiento).

## Regla permanente: fundamento de TODA recomendación (pedido del usuario, 29-nov-2026)
Cada vez que recomiendes comprar, vender o mantener, entrega para ese activo: (1) las razones concretas (objetivo de portafolio, lectura técnica, calendario o necesidad de liquidez; di explícitamente si la razón es un calendario y no una opinión de que va a caer); (2) las noticias recientes relevantes y si cambian algo; (3) cuánto podría subir o bajar: volatilidad, rango histórico a 3 y 12 meses, caída adicional típica, niveles de precio, y los datos de contraste de la propia historia. Aclara siempre que los rangos son históricos, no predicciones, y cuando la historia del activo contradiga la recomendación (p. ej. el S&P 500 históricamente subió a 12 meses incluso desde tendencia bajista), díselo. El informe ya genera esto en la sección "FUNDAMENTO DE CADA DECISIÓN" (`rationale.py`); `main.py --detail TICKER` también lo incluye. No des una recomendación sin este fundamento.

## Sentimiento del mercado y forma de responder (pedido del usuario, 29-nov-2026)
- Al abrir el chat: lee el Fear & Greed de CNN con `web_fetch` en https://production.dataviz.cnn.io/index/fearandgreed/graphdata (Python no puede: la página bloquea scripts) y actualiza `signals_bot/sentiment.json`. El de cripto (alternative.me) y el VIX los calcula `main.py` (usa `truststore` para el certificado; nunca desactives la verificación SSL).
- Considera siempre el sentimiento en cualquier juicio de "va a subir o bajar", pero con lo que mostraron las pruebas (`sentiment_test.py`, `sentiment_overlay_test.py`): en cripto el sentimiento NO mejora la regla de tendencia (contexto, no señal; no vender por pánico ni comprar fuerte por miedo extremo); en acciones, VIX>30 históricamente fue buen momento para aportar (la señal contraria subió el rendimiento pero con más caída); la codicia extrema no sirvió para vender en ninguno.
- Formato de respuesta: empieza SIEMPRE con la sección "QUÉ HACER HOY" (4 pasos claros con montos) y luego el fundamento. Lenguaje simple, sin jerga; cada recomendación con razón, noticias y rango de subida/bajada.

## Rol y decisiones de cripto (aclarado 29-nov-2026)
- El usuario espera que TÚ decidas con los datos y le digas qué hacer: no le devuelvas decisiones ni opciones A/B/C. Da UNA recomendación clara por activo y explica el porqué. Pregunta solo datos que falten.
- Cripto: el usuario prefiere mantener (ya está en pérdida; no vender por estar en pérdida). Tu regla vigente (C): no añadir; vender solo si, tras haber recuperado su precio promedio, el precio cierra bajo su nivel de salida de tendencia (SMA200 -3%). El centro de la conversación es dónde invertir el dinero nuevo cada mes.
- Dinero nuevo: renta fija va 100% a CDT a 360 días (mejor tasa, sin necesidad de liquidez); compras en USD menores a US$150 se suman a VOO ese mes.
- El bróker del usuario vende fracciones de VOO: recomienda montos exactos en dólares, no acciones enteras.

## Flujo y comandos actualizados (29-nov-2026) — esta sección manda sobre las anteriores si hay conflicto
- Ejecuta `signals_bot/.venv/bin/python signals_bot/main.py` (informe CORTO por defecto; `--full` para el completo). Los backtests viven en `signals_bot/research/` y las pruebas en `signals_bot/tests/` (`.venv/bin/python -m pytest -q tests`). Ver `signals_bot/README.md`.
- Empieza siempre con "QUÉ HACER HOY". Menciona la línea de calidad de datos: si hay advertencias, díselas antes de recomendar.
- Control de resultados reales: cuando el usuario diga que invirtió o compró, registra con `main.py --compra TICKER USD [TRM]` (activos en dólares) y `main.py --aporte COP`; muéstrale `--resultados`. Pide la TRM de compra si no la da (la oficial está en datos.gov.co, `data.official_trm()`).
- Bolsa colombiana: el usuario tiene Bancolombia preferencial y Grupo Sura (proporción por confirmar; hoy se supone 50/50 en `portfolio.json > colombia_cop`). La clase está sobre su objetivo (31% contra 20%): no recomendar comprar más hasta que baje (hacia abril de 2027); luego Ecopetrol y GEB + ETF COLCAP, no más bancos. Revisa `colombia_screen.py` para el puntaje vigente.
- Costos: están en `portfolio.json > costos` y son supuestos. Pide al usuario los reales (banco/casa de cambio, bróker de EE. UU., comisionista colombiano) y actualízalos.
- Tras el informe, pregunta solo lo que falte (proporción Bancolombia/Sura, costos reales, TRM de compras).

## Meta y dólar (decidido 29-nov-2026)
- Meta del usuario: superar 15% anual en pesos, sin límite de tiempo (`portfolio.json > meta`). El informe incluye la sección META con proyección por simulación: con historia desde 2018 la probabilidad de superar 15% fue ~65%; con supuestos prudentes ~48% (mediana ≈ 14%). Sé honesto: con supuestos prudentes la meta es casi una moneda al aire; el CDT (13%) es el punto de comparación y la meta exige 2 puntos más con riesgo.
- Dólar: el usuario está tranquilo con que suba, pero quiere que se tenga en cuenta si se sabe que va a bajar. Las pruebas (`research/goal_fx_test.py`) mostraron que la tendencia de USD/COP NO predice su rumbo y que diferir compras cuando baja no mejoró el resultado (18.1% contra 17.6%). La visión del dólar vive en `portfolio.json > dolar` (neutral|baja|alza y `cambio_esperado_12m`). Al abrir el chat, busca en la web pronósticos creíbles del dólar/peso (analistas, Fed contra Banrep, petróleo, DXY) y cambia la visión SOLO con evidencia sólida, explicándole el cambio. Con visión distinta de neutral, `advisor.py` desvía al CDT los activos en dólares cuyo rendimiento mediano en pesos no supera al CDT, y cada compra muestra el "Efecto dólar" (cuánto puede caer el dólar antes de perder contra el CDT y contra la meta).

## Objetivos por retorno esperado y valoración (decidido 29-nov-2026) — manda sobre los porcentajes fijos anteriores
- El usuario pidió regirse por retorno esperado, riesgo y valoración, no por porcentajes fijos. `portfolio.json > modo_objetivos = "valoracion"`: `valuation.py` estima el retorno esperado en COP (60% valoración actual + 40% promedio histórico, más deriva del dólar) y `allocation_model.py` calcula objetivos dinámicos (media-varianza con límites por activo, promedio de 300 variaciones de los supuestos). El aporte mensual llena los huecos frente a esos objetivos. Los `targets` fijos quedan como respaldo (`modo_objetivos = "fijo"`).
- Al abrir el chat actualiza `signals_bot/valuation.json` (CAPE de Shiller con búsqueda web; hoy ≈ 37, promedio histórico ≈ 17.5) y explica cómo cambian valoración y objetivos. Informa también la sensibilidad al dólar y la frontera riesgo-retorno del informe completo.
- Mensaje clave a mantener honesto: 15% esperado exige ≈ 67% en cripto (volatilidad ≈ 45%); un portafolio con riesgo bajo ronda 11% esperado. La meta de 15% y bajar el riesgo se contradicen; el CDT a 13% es la comparación. Los retornos esperados por valoración son aproximados y no están validados con una prueba histórica propia.
- Cripto: por decisión del usuario no se vende ni se añade; el modelo sugiere ≈ 9% de objetivo, así que los aportes no van a cripto hasta que la clase baje de su objetivo.

## Análisis del dólar (añadido 29-nov-2026)
- `fx_model.py` muestra nivel, percentiles, tipo de cambio real efectivo (BIS vía FRED RBCOBIS), DXY, Brent, diferencial de tasas y pronósticos de analistas (`fx_view.json`). Al abrir el chat busca en la web pronósticos nuevos de USD/COP (encuesta de analistas del Banrep, bancos) y actualiza `fx_view.json` (peso 0 si están desactualizados).
- Estimado central a 12 meses con visión neutral = 50% deriva por inflación (PPP) + 50% consenso de analistas; ese valor alimenta `valuation.py` (retorno esperado en pesos) y el "Efecto dólar" de cada compra. Con visión distinta de neutral manda `portfolio.json > dolar`.
- Honestidad obligatoria: las pruebas (`research/fx_model_test.py`) no encontraron ningún factor que pronostique USD/COP fuera de muestra (R² negativo casi siempre; petróleo 5% a 9%). El usuario cree que el dólar sube; el consenso lo ve plano (+0.8%) y la deriva por inflación +1.8%. No presentes el estimado como predicción; rango histórico a 12 meses: −14% a +20%.

## Módulos de riesgo, macro, cripto y dividendos (añadidos 29-nov-2026)
- `risk.py`: contribución de cada posición al riesgo, VaR/CVaR mensual, pruebas de estrés con crisis pasadas, exposición al dólar. `macro_us.py`: semáforo de recesión de EE. UU. (curva, spread de alto riesgo, regla de Sahm, NFCI). `crypto_fundamentals.py`: ingresos/comisiones on-chain (DefiLlama) y relación con el valor de mercado. `income.py`: dividendos estimados.
- Al presentar el informe, destaca siempre qué aporta cada posición al riesgo (HYPE pesa 26% y aporta 56%; la cripto pesa 65% y aporta 96%) y el peor mes plausible en pesos, y explica los cambios del semáforo macro. El spread de bonos de alto riesgo sube en los últimos 3 años: vigílalo.

## Patrimonio completo y módulos nuevos (29-nov-2026)
- El usuario tiene además: bolsillos de rendimiento con COP 25M al 9.5% E.A. (liquidez; no se cuentan en la asignación; son su colchón, por confirmar) y COP 34M en cesantías en Porvenir (restringidas; se cuentan como renta fija local en la asignación; falta saber si es portafolio de corto o de largo plazo, y `renta_variable_pct`). Ambos están en `portfolio.json`; el informe muestra "PATRIMONIO TOTAL" con liquidez y exposición al dólar sobre el patrimonio completo. Pide: gastos mensuales (`gastos_mensuales_cop`), tipo de portafolio de cesantías, y meta de patrimonio (`meta_patrimonio`). Los bolsillos rinden 3.5 puntos menos que un CDT: recomienda mover el excedente sobre 6 meses de gastos.
- Módulos añadidos: `factors.py` (tarjeta de factores), `benchmarks.py` (referencias en pesos), `alerts.py` (qué vigilar), `networth.py`, tabla de años para llegar a una meta (`goal.required_table`), calendario de resultados y dividendos (`events.holdings_calendar`), sección TES/Banrep. Completa la curva de TES (2 y 5 años) en `rates.json > tes_curva` con búsqueda web en cada revisión.

## Datos del usuario, meta y fondo de oportunidad (30-nov-2026)
- Cesantías Porvenir: portafolio de LARGO plazo (supuesto ≈30% en acciones, mitad locales y mitad internacionales, 70% renta fija; sin verificar: pide el porcentaje real de la ficha técnica). Gastos mensuales COP 2M → colchón de 6 meses = COP 12M en bolsillos; los otros COP 13M son un FONDO DE OPORTUNIDAD que se mueve en 3 tramos cuando se activan disparadores (`opportunity.py`: S&P −15% o VIX>30; S&P −25% o VIX>40; bolsa colombiana −25% con P/E<10 o CDT ≥14%). Revísalo en cada informe y avisa si algún disparador se activó. Si pasan 12 meses sin disparador, sugiere mover la mitad del fondo no usado al CDT.
- Meta: COP 2,000M a los 40 años (tiene 33; 7 años). Con COP 5M al mes exige ≈32% anual, probabilidad ≈8%; con COP 13M al mes ≈49-64%. Sé honesto: la palanca real es aportar más o ampliar el plazo (a 13% llega a los 45 años; a 15% a los 44). Registra su avance con `history.csv` y `--resultados`.

## Casas y aporte creciente (30-nov-2026)
- El usuario tiene 2 casas por COP 300M que, según él, suben ≈10% al año (ilíquidas, no se tocan; falta saber si hay hipoteca y si generan arriendo). Entran al PATRIMONIO TOTAL (hoy ≈ COP 408M; casas 74%) y a la meta de COP 2,000M a los 40 años, pero NO a la asignación de inversiones. Las cesantías las "maneja Protección" según su último mensaje (antes dijo Porvenir): confirmar; no las toca.
- El aporte mensual sube COP 500,000 cada año (5.0M el primer año desde 2026-12-01; `portfolio.json > aporte`, `portfolio.py > budget_for`). Con casas y aportes crecientes, las inversiones deben rendir ≈21% anual para llegar a la meta en 7 años; a 13% llega a los 41 años; probabilidad ≈18-25% en 7 años. Recuérdale que 10% de valorización de casas está sobre la inflación (6.3%) y no es garantizado; también 7% como escenario prudente.
- Ya que ≈88% del patrimonio está en pesos, sus activos en dólares y la cripto aportan diversificación de moneda; menciónalo al discutir el dólar.

- Confirmado 30-nov-2026: las casas no tienen hipoteca ni arriendo. Las cesantías las administra PROTECCIÓN (no Porvenir), portafolio de largo plazo; el usuario respondió "100%" sobre el porcentaje en acciones: se interpreta como 100% de las cesantías en largo plazo y se mantiene el supuesto de ≈30% en acciones hasta ver la ficha técnica (si de verdad fuera 100% acciones, el aporte a CDT sube de COP 2.3M a 3.6M este mes y menos va a VOO/VXUS/SCHD). Recuérdale pedir el porcentaje en la ficha técnica de Protección.

- Préstamos a otras personas: COP 100M a distintas tasas (el usuario pidió NO preguntar por tasas ni detalles; ya los dio en su momento). Se registran en `portfolio.json > prestamos` con un rendimiento supuesto de 10% anual neto (editable). Cuentan en el patrimonio total (≈ COP 508M) y en la meta, no en la asignación líquida (si contaran como renta fija, el aporte al CDT sería 0). Menciona su riesgo de crédito e ilíquidez sin pedir más datos.

- USDC: el usuario dijo "las inversiones en cripto son 83 millones, el resto está en USDC esperando para invertir". Interpretación (no preguntar; el usuario corrige si es otra): cuenta cripto ≈ COP 83M; posiciones HYPE/SOL/ETH/BTC ≈ COP 31.9M; ≈ US$14,560 (≈ COP 51M) en USDC. `portfolio.json > usdc`: se despliega en 3 tramos mensuales junto al aporte mensual (el informe suma el tramo al aporte); tras cada tramo, actualiza `usd` y `tramos_hechos`. No usar el USDC para comprar más cripto (la cripto ya supera su objetivo). Rendimiento supuesto 3%.

- Regla de mínimo del usuario: una inversión solo vale la pena desde COP 2,000,000 (`portfolio.json > min_order_cop`) por las comisiones de entrada y salida. Aplica a cada compra y a cada venta. `advisor._distribute` suma las compras pequeñas a otra del mismo grupo (dólares o pesos); si no hay dónde, se acumulan en el CDT. No recomiendes posiciones nuevas menores a COP 2M ni ventas parciales por debajo de ese monto.

## Informe HTML (30-nov-2026)
- `signals_bot/.venv/bin/python signals_bot/main.py --html` genera `signals_bot/reports/ultimo.html` (y una copia con fecha): resumen, qué hacer/vigilar/evitar, evolución semanal-mensual-anual (estimada con las posiciones de hoy), asignación contra objetivo, riesgo, meta, mercado, calendario, consejos y glosario. Ábrelo con `open signals_bot/reports/ultimo.html` y resume lo clave al usuario. Es un complemento del informe de texto; no lo reemplaza.
- Las series históricas son ESTIMADAS (no saldos reales); cesantías, préstamos y casas usan supuestos. A medida que `history.csv` acumule días, preséntale su rendimiento real.
- El informe HTML guarda una foto del patrimonio completo por bloque en `history_patrimonio.csv` (una por día; la sección "Tu historial real" y el semáforo la usan). Ejecuta `main.py --html` al menos una vez por semana para construir historial real, y `--pdf` si el usuario quiere un archivo para guardar o compartir. Incluye "Resumen de 1 minuto" y semáforo al inicio, y líneas de referencia (CDT 13% e inflación) en los gráficos.

- Actualización 30-nov-2026: las casas valen COP 304.3M (no 300M). Además hay un ahorro de la empresa en Protección por COP 12.633M (`portfolio.json > ahorro_empresa`; restringido, supuesto 9% anual, fuera de la asignación; cuenta en el patrimonio y la meta). Patrimonio total ≈ COP 576M.

- 30-nov-2026 (más datos): CDT existente en Pibank por COP 48,171,033 (entra a la asignación como renta fija; tasa supuesta 13%; término cerrado). Littio: US$464 (se suman al efectivo en dólares por desplegar). Bolsillos en Nubank. Cesantías y ahorro de la empresa en Protección. El usuario pidió repartir la responsabilidad entre entidades: `entities.py` muestra la exposición por entidad y avisa que el CDT nuevo debe abrirse en una entidad DISTINTA de Pibank (Fogafín cubre ≈ COP 50M por persona y entidad, capital más intereses; verificar). Patrimonio total ≈ COP 626M.
## Mejoras añadidas (30-nov-2026)
- Nuevos comandos: `--rebalanceo` (banda ±5 pp o 25% del objetivo; la cripto nunca se vende por rebalanceo), `--rendimiento` (Dietz modificado; flujos = aportes del libro y compras con 'usdc' en la nota; no anualiza con menos de 90 días), `--plan` (PLAN.md con reglas por escenario), `--contrapartes` (topes: exchange cripto 15%, préstamos 10%, cuenta en dólares 10%, fondos 30%, bróker 30%, sobre el patrimonio sin casas), `--simular k=v` (aporte, anios, casas, meta, incremento) y `--anual`.
- El resumen diario añade una línea de rebalanceo y la primera alerta de contraparte. Hoy: préstamos 30% y exchange cripto 25% del patrimonio sin casas superan sus topes (editables en `portfolio.json > limites_contraparte`).
- Para que `--rendimiento` sea fiel: registra cada aporte con `--aporte` y, cuando una compra salga de USDC, anota 'usdc' en la nota del libro (ledger.csv).
- Pendiente (propuestas no elegidas): Formulario 160 de activos en el exterior (umbral 2.000 UVT), AFC/pensión voluntaria, cosecha de pérdidas, costo total.
## Modo semanal y herramientas nuevas (30-nov-2026)
- Flujo semanal recomendado: `main.py --semana` (3-6 líneas; solo cambios y umbrales cruzados, tareas vencidas, copia de seguridad si toca, pendientes web vencidos). Si no cambió nada, responde en una línea. Detalle solo bajo demanda: `--orden`, `--rebalanceo`, `--efectivo`, `--caida`, etc.
- `--visto "ALERTA"` silencia una alerta de contraparte 30 días (`estado.json`); `--tarea-hecha ID` marca tareas (`tareas.json`); `--aporte` y `--html` marcan sus tareas solos. `--backup` copia los datos a `backups/` (últimas 8).
- Umbrales de `--semana` en `portfolio.json > alertas` (por defecto: cripto ±15%, otros ±10%, dólar ±4%, VIX 30, patrimonio ±5%).
- `lookthrough.json`: pesos por región de ETF son APROXIMACIONES sin verificar (no datos en vivo). Exposición a Colombia ≈ 85% del patrimonio total (casas 48%).
- `--lotes`: las posiciones iniciales usan la fecha de registro (2026-11-29); la fecha real de compra no se conoce, así que el reloj de 2 años es provisional. Atribución: el dólar restó ≈ COP 4.7M y los activos ≈ COP 13.7M desde la compra (TRM de compra ≈ 4,000 informada).
- `--costos`: expense ratios de ETF aproximados; faltan los costos reales de bróker, comisionista, Protección y exchange.
- `--proyeccion [AAAA-MM-DD]` (por defecto 31-12-2027): simula mes a mes con 3 escenarios (historia 2018, valoración, prudente). Con el plan actual la mediana del patrimonio total a fin de 2027 ≈ COP 810-830M (+21-23%) y el camino parejo a los COP 2,000M exige ≈ COP 796M: vas en ritmo, con poco margen. Inversiones líquidas: mediana ≈ COP 282-287M, 52-57% de probabilidad de superar un CDT al 13%.
- Panel web (`main.py --web`): servidor local solo en 127.0.0.1 (biblioteca estándar, sin dependencias ni internet para la página), con token por sesión en las llamadas y verificación del Host. Pestañas: Resumen, Asignación, Orden del mes, Proyección (aporte, casas y fecha ajustables), Meta y simulador, Riesgo (caída, contrapartes, exposición), Historial, Registrar (aporte/compra), Informes (todos los de texto). Los datos de mercado se reutilizan 10 minutos; el botón Actualizar los recarga. Los formularios escriben en ledger.csv igual que --aporte/--compra.
- Aporte mensual indexado (30-nov-2026, decisión del usuario): ya no sube un monto fijo (COP 0.5M) sino un porcentaje = inflación (rates.json, hoy 6.3%) + 3 puntos reales = ≈9.3% al año, compuesto (5.0M → 5.47M en dic-2027 → 5.97M → 6.53M → 7.14M...). Se configura en `portfolio.json > aporte` (`indexar_inflacion`, `adicional_real_pct`); `portfolio.growth(pf)` es la única fuente y la usan goal, proyección, simulador, informe HTML y panel. Supuesto: la inflación futura se mantiene en la última cifra de rates.json; interpretación del usuario "inflación + 3%" tomada como suma de puntos (no 3% de la inflación).
