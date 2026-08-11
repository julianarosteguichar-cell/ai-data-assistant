from datetime import date
import pytest
from ai_data_assistant.intents.engine import DeterministicIntentEngine, extract_date_range

@pytest.mark.parametrize(("question", "intent"), [("Resumen general", "general_summary"),
    ("Productos más baratos", "price_ranking"), ("Productos más caros", "price_ranking"),
    ("Precio promedio", "average_price"), ("Evolución de precios", "price_evolution"),
    ("Comparación entre retailers", "retailer_comparison"), ("Precio promedio por marca", "brand_comparison"),
    ("Precio promedio por categoría", "category_comparison"), ("Estado de ejecuciones del pipeline", "pipeline_status")])
def test_classification(question, intent): assert DeterministicIntentEngine().classify(question) == intent

def test_filter_extraction_and_parameters():
    plan = DeterministicIntentEngine().plan("Mostrame 5 productos baratos de notebooks debajo de 1200 USD")
    assert plan.filters.category == "Notebooks" and plan.filters.max_price == 1200
    assert plan.filters.limit == 5 and plan.parameters["max_price"] == 1200 and ":max_price" in plan.proposed_sql

def test_date_ranges():
    today = date(2026, 7, 21)
    assert extract_date_range("últimos seis meses", today).start == date(2026, 1, 22)
    assert extract_date_range("entre 2026-01-01 y 2026-02-01", today).end == date(2026, 2, 1)
