# Contribuir

1. Crear un entorno virtual con Python 3.11 o 3.12.
2. Instalar el proyecto con `pip install -e ".[dev]"`.
3. Trabajar únicamente con datos ficticios o expresamente autorizados.
4. No agregar secretos, rutas personales, resultados completos ni prompts de proveedores.
5. Mantener la generación SQL dentro de plantillas y el acceso analítico en modo de solo lectura.
6. Agregar pruebas para todo cambio de intención, métrica, insight, migración o exportación.
7. Ejecutar `pytest`, `python -m pip check` y `python -m compileall src app.py scripts tests`.
8. No habilitar proveedores o despliegues sin una decisión explícita del mantenedor.
