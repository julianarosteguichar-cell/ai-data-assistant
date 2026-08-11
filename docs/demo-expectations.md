# Valores controlados de la base demo

La semilla `20260721` produce una base pequeña y reproducible con estos invariantes, utilizados por los tests:

- 163 observaciones de precios en USD y nueve meses calendario (`2025-11` a `2026-07`).
- Seis productos regulares, cada uno observado en tres retailers durante nueve meses.
- Un producto `Demo Single Sample`, modelo `S1`, con una única observación; permite verificar advertencias por muestra insuficiente.
- Nueve pipelines: seis `success`, dos `partial_success` y uno `failed`.
- Nueve controles de calidad; los casos parciales y fallidos tienen registros afectados.
- Los análisis comparables usan `model` y exigen al menos dos retailers, por lo que `S1` queda fuera de `cheapest_retailer`.

Los importes se generan con una semilla fija. Los tests comparan ambas bases generadas y no dependen de información externa.
