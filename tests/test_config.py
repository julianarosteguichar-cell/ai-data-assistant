from ai_data_assistant.config import Settings

def test_defaults_are_safe():
    settings = Settings(_env_file=None)
    assert settings.assistant_mode == "deterministic"
    assert settings.max_query_rows <= 10_000
    assert "ai_api_key" not in settings.safe_diagnostics()

def test_relative_database_path_is_resolved():
    assert Settings(_env_file=None).resolved_database_url().startswith("sqlite:///")
