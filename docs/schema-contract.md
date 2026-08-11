# Contrato de esquema y métricas

La definición ejecutable de tablas y columnas está en `src/ai_data_assistant/schema/contract.py`; el catálogo de métricas está en `src/ai_data_assistant/schema/metrics.py`.

- `price_observations`: histórico de producto, modelo, marca, categoría, retailer, precio, moneda y fecha.
- `pipeline_runs`: ejecuciones, estados, conteos de ingesta y tipo de error.
- `data_quality_results`: controles, severidad, resultado y registros afectados.

Relación autorizada: `pipeline_runs.run_id = data_quality_results.run_id`. Las comparaciones de precios usan `model` —o, en una integración futura explícita, `external_product_id`— y requieren al menos dos retailers.

Una columna solo es válida si pertenece a una tabla visible en su alcance o fue proyectada explícitamente por una CTE/subconsulta. Que un nombre exista en otra tabla del contrato no lo habilita para el origen consultado.

Las 17 métricas autorizadas cubren precios mínimo, máximo, promedio y mediana; observaciones, productos, modelos y retailers; cambios absoluto y porcentual; desviación, rango y coeficiente de variación; tasas de rechazo, duplicados, éxito de pipeline y problemas de calidad.

La integración externa debe conservar este contrato o incorporar un adaptador explícito. El usuario configurado en `DATABASE_URL` debe tener permisos `SELECT` únicamente.

## Historial de la aplicación

`assistant_queries` pertenece exclusivamente a AI Data Assistant y no forma parte del esquema analítico. Además de los campos de trazabilidad de Fase 2, incorpora:

- `is_favorite`;
- `repeated_from_query_id`;
- `result_summary`;
- `insight_count`;
- `last_repeated_at`;
- `filters_json`.

Las migraciones son idempotentes. No se almacenan resultados completos, credenciales, prompts construidos, respuestas completas de proveedores ni configuración sensible. El dashboard de uso consulta únicamente esta tabla.
