from datetime import date
import pytest
from ai_data_assistant.intents import DeterministicIntentEngine, extract_date_range

@pytest.mark.parametrize(("question","start","end"), [
    ("hoy", date(2026,7,22), date(2026,7,22)), ("ayer", date(2026,7,21), date(2026,7,21)),
    ("esta semana", date(2026,7,20), date(2026,7,22)), ("semana pasada", date(2026,7,13), date(2026,7,19)),
    ("este trimestre", date(2026,7,1), date(2026,7,22)), ("trimestre pasado", date(2026,4,1), date(2026,6,30)),
    ("año pasado", date(2025,1,1), date(2025,12,31)), ("últimos 10 días", date(2026,7,12), date(2026,7,22)),
])
def test_relative_dates(question,start,end):
    result = extract_date_range(question, date(2026,7,22)); assert (result.start,result.end)==(start,end)

def test_invalid_explicit_date_order():
    with pytest.raises(ValueError): extract_date_range("entre 2026-03-01 y 2026-01-01", date(2026,7,22))

def test_explicit_dates_do_not_become_price_filters():
    plan = DeterministicIntentEngine().plan(
        "Variación de precios desde 2026-01-01 hasta 2026-07-01"
    )
    assert plan.filters.min_price is None
    assert plan.filters.max_price is None
    assert plan.date_range.start == date(2026, 1, 1)
    assert plan.date_range.end == date(2026, 7, 1)

@pytest.mark.parametrize(("question","intent"), [
    ("Variación de precios","price_change"), ("Volatilidad de precios","price_volatility"),
    ("Calidad de datos","data_quality"), ("Buscar notebooks","product_search"),
    ("Cantidad de productos por marca","product_count"), ("Retailer más barato","cheapest_retailer"),
    ("Dispersión de precios","price_dispersion"), ("Fallos del pipeline","pipeline_failures"),
])
def test_new_intents(question,intent): assert DeterministicIntentEngine().classify(question)==intent

@pytest.mark.parametrize("question", ["Variación de precios","Volatilidad de precios","Calidad de datos","Buscar notebooks",
    "Cantidad de productos por marca","Retailer más barato","Dispersión de precios","Fallos del pipeline"])
def test_new_intents_execute(question, demo_path):
    from ai_data_assistant.analysis import AnalysisService
    from ai_data_assistant.database import ReadOnlyDatabase
    from ai_data_assistant.providers import DeterministicProvider
    response = AnalysisService(DeterministicProvider(), ReadOnlyDatabase(f"sqlite:///{demo_path}")).analyze(question)
    assert response.result.row_count > 0 and response.summary

def test_new_explanation_warning_and_visualization(demo_path):
    from ai_data_assistant.analysis import AnalysisService
    from ai_data_assistant.database import ReadOnlyDatabase
    from ai_data_assistant.providers import DeterministicProvider
    from ai_data_assistant.visualization import build_chart
    service = AnalysisService(DeterministicProvider(), ReadOnlyDatabase(f"sqlite:///{demo_path}"))
    response = service.analyze("Volatilidad de precios")
    assert "coeficiente" in response.summary.lower()
    assert build_chart(response.plan, response.result.rows) is not None
