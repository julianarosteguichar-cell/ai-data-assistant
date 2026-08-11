import pytest
from ai_data_assistant.analysis import AnalysisService
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.export import to_csv, to_excel
from ai_data_assistant.history import HistoryRepository
from ai_data_assistant.logging_config import redact
from ai_data_assistant.providers import DeterministicProvider, OllamaProvider
from ai_data_assistant.visualization import build_chart

def test_analysis_chart_export_and_history(demo_path, tmp_path):
    db = ReadOnlyDatabase(f"sqlite:///{demo_path}"); history = HistoryRepository(f"sqlite:///{tmp_path / 'history.db'}")
    response = AnalysisService(DeterministicProvider(), db, history).analyze("Precio promedio por marca")
    assert response.result.row_count == 3 and "menor precio promedio" in response.summary.lower()
    assert build_chart(response.plan, response.result.rows) is not None
    assert b"average_price" in to_csv(response) and len(to_excel(response)) > 1000
    assert len(history.list_recent()) == 1

def test_pipeline_explanation_is_data_backed(demo_path):
    response = AnalysisService(DeterministicProvider(), ReadOnlyDatabase(f"sqlite:///{demo_path}")).analyze("Estado del pipeline")
    assert "9 ejecuciones" in response.summary and "6 finalizaron" in response.summary

def test_provider_stub_does_not_call_network():
    plan = OllamaProvider().plan("hola")
    assert plan.fallback_used and plan.provider == "deterministic"

def test_secret_redaction():
    assert redact({"api_key": "real", "nested": {"password": "x"}}) == {"api_key": "***", "nested": {"password": "***"}}
