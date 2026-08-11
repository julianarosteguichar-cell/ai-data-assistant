# Arquitectura final

## Flujo de confianza

```text
Pregunta
  -> proveedor determinístico u Ollama opcional
  -> propuesta JSON sin SQL
  -> ProviderPlanProposal y QueryPlan (Pydantic)
  -> reglas de intenciones y métricas autorizadas
  -> generador SQL interno basado en plantillas
  -> parser AST sqlglot
  -> SQLite mode=ro + query_only + timeout
  -> QueryResult
  -> explicación factual + gráfico permitido + exportación
  -> metadatos e hash SQL en assistant_history.db
```

El proveedor nunca controla el SQL ejecutado. Si Ollama no está configurado, falla, excede el timeout, devuelve JSON inválido, baja confianza o nombres inventados, el proveedor genera un plan determinístico y marca `fallback_used` y `fallback_reason`.

## Límites de confianza

- `schema/contract.py` define tablas y columnas visibles.
- `schema/metrics.py` define métricas, dimensiones, unidades y mínimos.
- `intents/engine.py` es la única capa que construye SQL.
- `sql/validator.py` analiza tablas, columnas dentro de su origen real, alias, columnas proyectadas por CTE/subconsultas, joins, funciones y límites mediante AST.
- `database/connection.py` aplica una segunda barrera de solo lectura.
- El historial no conserva prompts, respuestas del modelo ni SQL completo.

Solo se autoriza la relación `pipeline_runs.run_id = data_quality_results.run_id`; se rechazan relaciones cruzadas, naturales o entre conjuntos de tablas sin contrato. Las CTE recursivas también quedan fuera del subconjunto permitido.

Ollama se integra directamente mediante su API HTTP para evitar LangChain. El extractor admite JSON directo, bloques de código y texto adicional acotado; aplica como máximo una reparación de comas finales. La implementación se validó con mocks; no se afirma disponibilidad de un servidor local real.

## Business Analyst Layer

Después de la ejecución, `analysis/insights.py` recibe únicamente `QueryPlan`, `QueryResult`, el resumen factual y las advertencias. Produce modelos Pydantic `BusinessInsight` y `ExecutiveSummary`.

La capa calcula hallazgos principales, extremos, cambios, tendencias, dispersión, volatilidad, concentración y cobertura cuando los datos lo permiten. Cada insight declara categoría, métrica de soporte, severidad, confianza y cantidad de evidencia. No consulta servicios externos ni infiere causas.

`analysis/related.py` contiene un catálogo determinístico de consultas relacionadas y preguntas de inicio. Cada sugerencia tiene intención declarada y se valida con el mismo motor antes de ejecutarse.

## Persistencia de producto

`assistant_history.db` permanece separado de la fuente analítica. Guarda pregunta saneada, hash SQL, intención, proveedores, duración, filas, advertencias, resumen corto, cantidad de insights, filtros y relaciones de repetición.

Favoritos es una marca reversible; quitar un favorito no elimina historial. El dashboard agrega exclusivamente `assistant_queries` y nunca mezcla estos datos con `pipeline_runs`.

## Presentación y exportación

Streamlit prioriza el resumen ejecutivo, hallazgos, KPIs, tabla y gráfico. QueryPlan, SQL, proveedores y tiempos permanecen en detalles técnicos expandibles.

CSV contiene solo resultados tabulares. Excel incorpora resumen ejecutivo, hallazgos, resultados, filtros, QueryPlan, metadatos, advertencias y limitaciones. Las cadenas se sanean y las celdas con prefijos de fórmula se neutralizan.
