from __future__ import annotations

from ai_data_assistant.analysis import AnalysisService
from ai_data_assistant.config import get_settings
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.providers import DeterministicProvider


QUESTIONS = {
    "general_summary": "Resumen general",
    "price_ranking": "Productos más baratos",
    "average_price": "Precio promedio",
    "price_evolution": "Evolución de precios",
    "retailer_comparison": "Comparación entre retailers",
    "brand_comparison": "Precio promedio por marca",
    "category_comparison": "Precio promedio por categoría",
    "pipeline_status": "Estado de ejecuciones del pipeline",
    "price_change": "Variación de precios",
    "price_volatility": "Volatilidad de precios",
    "data_quality": "Calidad de datos",
    "product_search": "Buscar notebooks debajo de 1200 USD",
    "product_count": "Cantidad de productos por marca",
    "cheapest_retailer": "Retailer más barato",
    "price_dispersion": "Dispersión de precios",
    "pipeline_failures": "Fallos del pipeline",
}


def main() -> None:
    settings = get_settings()
    database = ReadOnlyDatabase(
        settings.resolved_database_url(),
        settings.max_query_rows,
        settings.query_timeout_seconds,
    )
    service = AnalysisService(DeterministicProvider(), database)
    try:
        for expected_intent, question in QUESTIONS.items():
            response = service.analyze(question)
            if response.plan.intent != expected_intent:
                raise AssertionError(
                    f"{question!r}: se esperaba {expected_intent}, se obtuvo {response.plan.intent}"
                )
            if not response.summary:
                raise AssertionError(f"{expected_intent}: explicación vacía")
            print(f"{expected_intent}: OK ({response.result.row_count} filas)")
    finally:
        database.close()


if __name__ == "__main__":
    main()
