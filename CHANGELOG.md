# Changelog

## 0.3.1 - 2026-07-28

- Preparación para instalación reproducible desde un clon limpio.
- Metadatos de paquete, versión interna y licencia MIT completa y sincronizada.
- Instrucciones de instalación para Windows, macOS y Linux.
- Reglas ampliadas para excluir entornos, builds, editores, caches y datos generados.

## 0.3.0 - 2026-07-23

- Business Analyst Layer determinística con `BusinessInsight` y `ExecutiveSummary`.
- Hallazgos, tendencias, extremos, concentración, cobertura, advertencias y limitaciones basados en resultados.
- Consultas relacionadas y sugerencias de inicio ejecutables.
- Historial con favoritos, repetición, búsqueda, filtros y metadatos enriquecidos.
- Dashboard de uso aislado de `pipeline_runs`.
- Explorador guiado con vista previa y validación métrica/dimensión.
- Excel ejecutivo con ocho hojas y protección frente a fórmulas.
- Interfaz Streamlit reorganizada para priorizar información de negocio.
- Documentación y limpieza de artefactos para portfolio.

## 0.2.0 - 2026-07-22

- Fase 2: validación estructural SQL con `sqlglot`, catálogo central de 17 métricas y ocho intenciones nuevas.
- Ollama opcional con JSON/Pydantic, SQL generado internamente y fallback determinístico.
- Fechas relativas ampliadas, explicaciones y gráficos analíticos, historial con migración idempotente.
- Base demo ampliada con un caso de muestra insuficiente y estados `partial_success`.
- Validación por alcance de columnas y proyecciones, relación de joins autorizada, bloqueo de CTE recursivas y redacción reforzada de rutas.
- Rango explícito `desde ... hasta ...`, filtros de precio separados de la interpretación temporal y coherencia integral de `QueryPlan`.

## 0.1.0 - 2026-07-21

- Fase 1: base demo, acceso de solo lectura, seguridad SQL, motor determinístico,
  interfaz Streamlit, historial separado, exportación y tests.
