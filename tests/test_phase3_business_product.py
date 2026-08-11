from io import BytesIO

from openpyxl import load_workbook

from ai_data_assistant.analysis import AnalysisService, HOME_SUGGESTIONS, build_executive_summary, related_queries
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.export import to_excel
from ai_data_assistant.history import HistoryRepository
from ai_data_assistant.intents import DeterministicIntentEngine
from ai_data_assistant.models import QueryResult
from ai_data_assistant.providers import DeterministicProvider
from ai_data_assistant.ui import (
    format_currency, format_percentage, format_result_frame, validate_explorer_selection,
)


def _service(demo_path, tmp_path):
    history = HistoryRepository(f"sqlite:///{tmp_path / 'phase3-history.db'}")
    service = AnalysisService(
        DeterministicProvider(), ReadOnlyDatabase(f"sqlite:///{demo_path}"), history
    )
    return service, history


def test_insights_cover_trend_comparison_and_followups(demo_path, tmp_path):
    service, _ = _service(demo_path, tmp_path)
    evolution = service.analyze("Evolución de precios")
    assert 2 <= len(evolution.executive_summary.key_findings) <= 5
    assert any("aumentó" in item.statement or "disminuyó" in item.statement
               for item in evolution.executive_summary.key_findings)
    comparison = service.analyze("Precio promedio por marca")
    assert any(item.title == "Máximo observado" for item in comparison.executive_summary.key_findings)
    assert 2 <= len(comparison.executive_summary.recommended_followups) <= 4


def test_insights_handle_no_data_and_small_samples():
    engine = DeterministicIntentEngine()
    plan = engine.plan("Volatilidad de precios")
    empty = build_executive_summary(
        plan, QueryResult(columns=[], rows=[], row_count=0, execution_ms=0),
        "No hay datos.", ["Muestra insuficiente"],
    )
    assert not empty.key_findings and empty.limitations and empty.warnings
    small = QueryResult(
        columns=["product", "coefficient_variation", "observations"],
        rows=[{"product":"Demo", "coefficient_variation":12.0, "observations":1}],
        row_count=1, execution_ms=0,
    )
    summary = build_executive_summary(plan, small, "Resultado con muestra pequeña.", [])
    assert summary.limitations
    assert any(item.confidence < 1 for item in summary.key_findings)


def test_related_and_home_suggestions_are_deterministically_executable():
    engine = DeterministicIntentEngine()
    for intent in engine.catalog:
        suggestions = related_queries(intent)
        assert 2 <= len(suggestions) <= 4
        for suggestion in suggestions:
            assert engine.classify(suggestion.question) == suggestion.intent
    for suggestions in HOME_SUGGESTIONS.values():
        for suggestion in suggestions:
            assert engine.classify(suggestion.question) == suggestion.intent


def test_favorites_repetition_filters_and_usage_dashboard(demo_path, tmp_path):
    service, history = _service(demo_path, tmp_path)
    first = service.analyze("Resumen general")
    assert history.set_favorite(first.history_query_id, True)
    favorite = history.list_recent(favorites_only=True)
    assert len(favorite) == 1 and favorite[0]["is_favorite"] == 1
    repeated = service.repeat(first.history_query_id)
    assert repeated.history_query_id != first.history_query_id
    assert repeated.plan.filters == first.plan.filters
    source = history.get_query(first.history_query_id)
    assert source and source["is_favorite"] == 1
    rows = history.list_recent(intent="general_summary", provider="deterministic", status="success",
                               search="Resumen")
    assert len(rows) == 2
    assert any(row["repeated_from_query_id"] == first.history_query_id for row in rows)
    dashboard = history.usage_dashboard()
    assert dashboard["total_queries"] == 2
    assert dashboard["successful_queries"] == 2
    assert dashboard["favorite_queries"] == 1
    assert dashboard["top_intents"][0]["intent"] == "general_summary"
    assert history.set_favorite(first.history_query_id, False)
    assert not history.list_recent(favorites_only=True)


def test_empty_usage_dashboard(tmp_path):
    dashboard = HistoryRepository(f"sqlite:///{tmp_path / 'empty.db'}").usage_dashboard()
    assert dashboard["total_queries"] == 0
    assert dashboard["top_intents"] == []


def test_enriched_excel_contains_expected_sheets(demo_path, tmp_path):
    service, _ = _service(demo_path, tmp_path)
    response = service.analyze("Precio promedio por marca")
    workbook = load_workbook(BytesIO(to_excel(response)), read_only=True)
    assert {
        "Resumen ejecutivo", "Hallazgos", "Resultados", "Filtros", "QueryPlan",
        "Metadatos", "Advertencias", "Limitaciones",
    } <= set(workbook.sheetnames)
    assert workbook["Hallazgos"].max_row >= 3


def test_explorer_validation_and_business_formatting():
    plan = DeterministicIntentEngine().plan("Precio promedio por marca")
    assert not validate_explorer_selection(plan, "average_price", "brand")
    assert validate_explorer_selection(plan, "standard_deviation", "brand")
    assert validate_explorer_selection(plan, "average_price", "model")
    assert format_currency(1234.5, "USD") == "USD 1,234.50"
    assert format_percentage(-8.4) == "-8.40%"
    frame = format_result_frame([
        {"currency":"USD", "average_price":1000, "percentage_change":8.4}
    ])
    assert frame.iloc[0]["average_price"] == "USD 1,000.00"
    assert frame.iloc[0]["percentage_change"] == "8.40%"
