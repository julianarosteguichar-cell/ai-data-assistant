# AI Data Assistant

Herramienta profesional de análisis de negocio que transforma preguntas controladas en planes estructurados, SQL interno seguro, resultados trazables, visualizaciones e insights ejecutivos. Funciona de forma determinística y local; no necesita API keys.

## Qué aporta

- 16 intenciones para precios, productos, comparaciones, evolución, calidad y pipelines.
- `QueryPlan` validado con Pydantic y catálogo central de 17 métricas.
- SQL generado exclusivamente por plantillas internas y validado como AST con `sqlglot`.
- Business Analyst Layer determinística: titular, hallazgos, tendencias, comparaciones, cobertura, advertencias y limitaciones.
- Consultas relacionadas ejecutables y preguntas de inicio organizadas por categoría.
- Historial propio con búsqueda, filtros, favoritos, repetición y dashboard de uso.
- Exportación CSV de resultados y Excel con resumen ejecutivo, hallazgos, QueryPlan y metadatos.
- SQLite analítico abierto en modo de solo lectura y un historial físicamente separado.

## Arquitectura

```text
Pregunta o Explorador guiado
  -> proveedor determinístico / Ollama opcional
  -> QueryPlan Pydantic
  -> generador SQL interno
  -> validador AST sqlglot
  -> base analítica de solo lectura
  -> resultados estructurados
  -> Business Analyst Layer
  -> resumen ejecutivo + gráfico + consultas relacionadas
  -> historial, favoritos, dashboard y exportación
```

El proveedor nunca controla el SQL ejecutado. Ollama solo puede proponer JSON estructurado y siempre tiene fallback determinístico. OpenAI-compatible permanece como stub.

La arquitectura detallada está en [docs/architecture.md](docs/architecture.md) y el contrato de datos en [docs/schema-contract.md](docs/schema-contract.md).

## Instalación y ejecución local

Requiere Python 3.11 o superior. El modo predeterminado no necesita servicios externos.

Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python scripts\reset_demo.py
streamlit run app.py
```

macOS o Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/reset_demo.py
streamlit run app.py
```

Como alternativa, `python -m pip install -r requirements.txt` instala la aplicación y las herramientas de prueba desde el archivo de requisitos.

Abrir `http://localhost:8501`. La base demo tiene semilla fija, 163 observaciones, nueve ejecuciones de pipeline y nueve controles de calidad.

No es necesario crear `.env` para la demo. Para personalizar la configuración:

```powershell
Copy-Item .env.example .env
```

No versionar el archivo `.env`.

## Ejemplos

- `Resumen general`
- `Precio promedio por marca`
- `Evolución de precios`
- `Variación de precios últimos 3 meses`
- `Volatilidad de precios`
- `Retailer más barato`
- `Calidad de datos`
- `Fallos del pipeline`

## Seguridad

- Solo se permiten `SELECT` y CTE de lectura no recursivas.
- Tablas, columnas, alias, proyecciones, joins y funciones se validan estructuralmente.
- SQLite usa `mode=ro` y `PRAGMA query_only=ON`.
- Se aplican parámetros, límite de filas y timeout.
- No se guardan prompts construidos, respuestas de modelos, resultados completos, credenciales ni rutas personales.
- La exportación protege celdas frente a fórmulas inyectadas.

## Validación

```powershell
python scripts\verify_schema.py
python scripts\verify_phase2.py
python scripts\verify_phase3.py
pytest
python -m pip check
python -m compileall src app.py scripts tests
```

Pytest no realiza llamadas reales a Ollama.

Si se desea ejecutar solo la aplicación, sin dependencias de desarrollo:

```powershell
python -m pip install -e .
```

## Portfolio

El producto incluye demo reproducible, documentación, licencia MIT, guía de contribución y una lista de capturas manuales en [docs/screenshots/README.md](docs/screenshots/README.md). No se incluyen capturas generadas o falsas.

## Publicación en GitHub

El repositorio local usa la rama `main`. Antes del primer commit, configure su identidad Git y reemplace la URL del remoto por la del repositorio creado en GitHub:

```powershell
git config user.name "Tu Nombre"
git config user.email "tu-email@example.com"
git add .
git commit -m "Initial release"
git remote add origin https://github.com/USUARIO/REPOSITORIO.git
git push -u origin main
```

Revise siempre `git status --short --ignored` antes del commit. `.env`, entornos virtuales, bases locales, logs, caches y exportaciones están excluidos por `.gitignore`.

## Limitaciones

- No existe generación libre de SQL.
- El lenguaje determinístico está limitado al catálogo documentado.
- La demo utiliza una sola moneda; no hay conversión monetaria.
- MySQL y un servidor Ollama real requieren validación en un entorno controlado.
- Los insights describen evidencia disponible y nunca atribuyen causas externas.
- No hay despliegue, Docker, CI/CD ni proveedor OpenAI-compatible real.

## Independencia

Este repositorio es completamente independiente de Retail Intelligence Platform. No importa sus módulos, no usa sus rutas y no modifica sus datos. Una integración futura debe realizarse mediante un contrato explícito y credenciales de solo lectura.
