import json
import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine, inspect, text
from ai_data_assistant.history import HistoryRepository
from ai_data_assistant.history.repository import safe_message
from ai_data_assistant.models import QueryFilters, QueryPlan
from ai_data_assistant.providers import OllamaProvider, extract_json_object

def test_json_direct_fenced_extra_and_repair():
    assert extract_json_object('{"intent":"general_summary"}')["intent"] == "general_summary"
    assert extract_json_object('texto ```json\n{"intent":"general_summary"}\n``` fin')["intent"] == "general_summary"
    assert extract_json_object('{"intent":"general_summary",}')["intent"] == "general_summary"
    nested = 'antes ```json\n{"intent":"product_search","filters":{"category":"Notebooks"}}\n``` después'
    assert extract_json_object(nested)["filters"]["category"] == "Notebooks"

def test_invalid_query_plan_is_rejected():
    with pytest.raises(ValidationError):
        QueryPlan.model_validate({"intent":"general_summary", "normalized_question":"resumen",
            "required_tables":[], "proposed_sql":"SELECT 1"})
    with pytest.raises(ValidationError):
        QueryPlan.model_validate({"intent":"general_summary", "normalized_question":"resumen",
            "required_tables":["price_observations"], "metrics":["invented"],
            "proposed_sql":"SELECT 1"})
    with pytest.raises(ValidationError):
        QueryFilters(min_price=100, max_price=10)

def test_ollama_mock_success_and_no_sql_execution():
    body = {"intent":"price_volatility","metrics":["standard_deviation"],"required_tables":["price_observations"],"confidence":0.9,"chart_type":"scatter"}
    provider = OllamaProvider(model="demo", transport=lambda *_: json.dumps(body))
    plan = provider.plan("Volatilidad de precios")
    assert plan.provider == "ollama" and not plan.fallback_used and plan.proposed_sql.startswith("SELECT")

def test_ollama_fallback_for_timeout_low_confidence_and_inventions():
    timeout = OllamaProvider(model="demo", transport=lambda *_: (_ for _ in ()).throw(TimeoutError()))
    low = OllamaProvider(model="demo", transport=lambda *_: '{"intent":"general_summary","confidence":0.1}')
    invented = OllamaProvider(model="demo", transport=lambda *_: '{"intent":"general_summary","metrics":["magic"],"confidence":0.9}')
    table = OllamaProvider(model="demo", transport=lambda *_: '{"intent":"general_summary","required_tables":["users"],"confidence":0.9}')
    mismatch = OllamaProvider(model="demo", transport=lambda *_: '{"intent":"general_summary","metrics":["standard_deviation"],"confidence":0.9}')
    assert all(p.plan("Resumen general").fallback_used for p in (timeout,low,invented,table,mismatch))

def test_history_migration_is_idempotent(tmp_path):
    url = f"sqlite:///{tmp_path/'history.db'}"; engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE assistant_queries (id INTEGER PRIMARY KEY, query_id TEXT, created_at TEXT, original_question TEXT, normalized_question TEXT, intent TEXT, provider TEXT, status TEXT, sql_hash TEXT, rows_returned INTEGER, execution_ms REAL, chart_type TEXT, error_type TEXT, error_message TEXT)"))
    HistoryRepository(url); HistoryRepository(url)
    columns = {c["name"] for c in inspect(engine).get_columns("assistant_queries")}
    assert {"requested_provider","fallback_used","metric_names","date_from",
            "is_favorite","repeated_from_query_id","result_summary","insight_count",
            "last_repeated_at","filters_json"} <= columns

def test_history_redacts_secrets_credentials_and_personal_paths():
    message = safe_message(
        "token=abc https://user:pass@example.test C:\\Users\\Alice\\My Project\\secret.txt"
    )
    assert "abc" not in message and "user:pass" not in message and "Alice" not in message
