# signals_bot: asistente de inversión de largo plazo (Colombia)

Se ejecuta **a mano**, al abrir el chat (no hay tareas automáticas). Da señales de compra, mantener o vender con razones,
noticias y rangos históricos de subida/bajada, y reparte tu aporte mensual en COP.

## Uso
```
.venv/bin/python main.py                 # RESUMEN compacto (≈20 líneas; predeterminado, ahorra tokens)
.venv/bin/python main.py --pendientes    # qué datos necesitan búsqueda web (y --hecho para marcarlos)
.venv/bin/python main.py --corto         # informe corto (una página)
.venv/bin/python main.py --full          # informe completo
.venv/bin/python main.py --detail NVDA   # un activo (razones, rangos, noticias)
.venv/bin/python main.py --news          # titulares de tus posiciones
.venv/bin/python main.py --resultados    # resultados reales según ledger.csv
.venv/bin/python main.py --compra VOO 500 [TRM] [AAAA-MM-DD]   # registra una compra en USD
.venv/bin/python main.py --aporte 5000000 [AAAA-MM-DD]          # registra un aporte en COP
.venv/bin/python main.py --calidad       # revisa la calidad de los datos
.venv/bin/python main.py --pdf           # lo mismo y además un PDF (necesita Google Chrome)
.venv/bin/python main.py --rebalanceo    # desvío de cada clase frente a su objetivo (bandas ±5 pp o 25%)
.venv/bin/python main.py --rendimiento   # rentabilidad real (Dietz modificado) contra CDT, inflación y meta
.venv/bin/python main.py --plan          # plan por escenarios; se guarda en PLAN.md
.venv/bin/python main.py --contrapartes  # concentración por entidad/plataforma, con topes
.venv/bin/python main.py --simular aporte=8000000 anios=10 casas=0.07   # simulador de la meta (sin args: tabla de escenarios)
.venv/bin/python main.py --anual         # revisión anual
.venv/bin/python main.py --proyeccion   # proyección mes a mes hasta fin de 2027
.venv/bin/python main.py --web           # PANEL WEB interactivo (http://127.0.0.1:8765): gráficos, simuladores, registro de aportes/compras
.venv/bin/python main.py --semana        # REVISIÓN SEMANAL (recomendada): solo lo que cambió, 3-6 líneas; hace la copia de seguridad si toca
.venv/bin/python main.py --orden         # orden del aporte: qué comprar, COP/USD, cuánto cambiar
.venv/bin/python main.py --json          # lo esencial en JSON compacto
.venv/bin/python main.py --tareas | --tarea-hecha ID | --visto "NOMBRE ALERTA" | --backup
.venv/bin/python main.py --exposicion    # look-through por región/moneda, Colombia sobre el patrimonio total, traslape de ETF
.venv/bin/python main.py --atribucion    # resultado en COP: ¿activo o dólar?
.venv/bin/python main.py --lotes         # lotes FIFO, ganancia y reloj de 2 años
.venv/bin/python main.py --dividendos    # ingreso estimado y próximas fechas
.venv/bin/python main.py --efectivo      # efectivo ocioso y metas por bolsillo
.venv/bin/python main.py --caida         # ¿cuánto pierdes en una caída fuerte?
.venv/bin/python main.py --costos        # costo total anual (lo informado)
.venv/bin/python main.py --compra VOO 500 --nota usdc   # nota 'usdc' marca compras pagadas con USDC (para --rendimiento)
.venv/bin/python main.py --html          # informe HTML (semana, mes, año, riesgo, meta, consejos) en reports/ultimo.html
.venv/bin/python main.py --review        # ¿acertaron las señales pasadas? (signals_log.csv)
.venv/bin/python -m pytest -q tests      # pruebas automáticas
```

## Archivos que editas
- `portfolio.json`: posiciones, precios promedio, aporte mensual, objetivos por clase, costos, plan de cripto.
- `rates.json`: tasas de Colombia (CDT, cuenta remunerada, TES, inflación). Se actualizan al abrir el chat.
- `portfolio.json > aporte`: `base_cop`, `inicio`, `indexar_inflacion` (true = el aporte sube cada año con la inflación de `rates.json` más `adicional_real_pct`) o `incremento_pct_anual` para un % fijo.
- `portfolio.json > rebalanceo` (`banda_pp`, `banda_relativa`) y `limites_contraparte` (topes por tipo de entidad) son opcionales.
- `portfolio.json > alertas` (umbrales de `--semana`: cripto_semana, activo_semana, dolar_semana, vix, patrimonio_semana) y `caida` (choques de `--caida`) son opcionales. `lookthrough.json` y `tareas.json` se crean solos y se editan a mano.
- `events.json`: calendario (FOMC, etc.). `sentiment.json`: Fear & Greed de CNN (lo actualiza el asistente).
- `ledger.csv`: libro de compras, ventas y aportes. `history.csv`: valor diario del portafolio (se guarda solo).

## Estructura
- Núcleo: `data.py` (precios con caché y validación), `indicators.py`, `signals.py`, `analysis.py`, `advisor.py` (reparto del aporte),
  `report.py` (informes), `rationale.py` (fundamento y rangos), `sentiment.py`, `macro.py` (Fed, dólar), `news.py`,
  `colombia_screen.py` (filtro de acciones colombianas), `valuation.py` y `allocation_model.py` (retorno esperado, valoración y objetivos dinámicos), `goal.py` (meta y proyección), `fx.py` (efecto del dólar), `fx_model.py` (análisis del dólar y pronósticos), `risk.py` (riesgo, VaR, estrés), `macro_us.py` (semáforo de recesión), `crypto_fundamentals.py` (DefiLlama), `income.py` (dividendos), `factors.py` (factores), `benchmarks.py` (referencias), `alerts.py` (qué vigilar), `networth.py` (patrimonio total), `ledger.py`, `taxes.py`, `events.py`, `rebalance.py` (bandas), `performance.py` (rentabilidad real), `playbook.py` (plan por escenarios), `simular.py` (qué pasa si), `anual.py` (revisión anual), `semana.py` (cambios semanales), `orden.py`, `tareas.py` (+ `tareas.json`), `estado.py` (alertas silenciadas), `backup.py`, `exposicion.py` (+ `lookthrough.json`), `lotes.py`, `dashboard.py` + `dashboard.html` (panel web local), `dividendos.py`, `analisis_extra.py` (efectivo, bolsillos, caída, costos).
- `research/`: pruebas históricas (backtests, robustez, DCA, sentimiento, reglas de venta). Ejecutar desde cualquier carpeta: `.venv/bin/python research/robustness_test.py`.
- `legacy/`: Telegram y tareas automáticas, desactivados.
- `tests/`: pruebas automáticas.

## Hallazgos que sostienen las recomendaciones (ver `research/`)
- Acciones y ETFs de EE. UU.: la regla de tendencia no superó a comprar y mantener (0% de las combinaciones de parámetros; bootstrap 5-9%). Se aporta cada mes sin vender por señal.
- Cripto (BTC, ETH): la regla redujo la caída máxima en todas las combinaciones y superó a comprar y mantener en rendimiento fuera de muestra, pero la ventaja en rendimiento de BTC es estadísticamente incierta (52% en bootstrap).
- Acciones colombianas sueltas: ninguna regla probada superó a comprar y mantener. Ecopetrol: la regla empeora el resultado.
- Sentimiento (Fear & Greed, VIX): en cripto no mejora la regla; en acciones, VIX>30 históricamente fue buen momento para aportar.
- Aportes periódicos: filtrar los aportes por clima de mercado no mejoró el rendimiento.
- Fed: poco poder predictivo; solo contexto.

## Limitaciones
- Yahoo Finance es la fuente de precios: se valida (datos atrasados, saltos, TRM oficial, ADR de Ecopetrol), pero no es una fuente institucional.
- Los rangos de subida/bajada son históricos, no predicciones. Pocos ciclos de cripto; HYPE no tiene historia suficiente.
- Los impuestos y costos son supuestos configurables; no es asesoría financiera ni tributaria.

## Meta y dólar
- Meta: superar 15% anual en pesos (`portfolio.json > meta`). `goal.py` proyecta con simulación; `research/goal_fx_test.py` documenta las pruebas.
- La tendencia del dólar no predijo su rumbo; la visión del dólar (`portfolio.json > dolar`) se define con evidencia y se aplica en `fx.py` y `advisor.py`.

## Objetivos por valoración
`portfolio.json > modo_objetivos = "valoracion"` usa `valuation.json` (CAPE y supuestos) para estimar retornos esperados y calcular los objetivos; `"fijo"` vuelve a los porcentajes de `targets`.
