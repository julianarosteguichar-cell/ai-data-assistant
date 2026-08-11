import pytest
from ai_data_assistant.sql import SQLSecurityError, SQLValidator

@pytest.fixture
def validator(): return SQLValidator(max_rows=20)

@pytest.mark.parametrize("sql", [
    "WITH x AS (SELECT * FROM sqlite_master) SELECT * FROM x",
    "SELECT p.price FROM price_observations p JOIN users u ON p.id=u.id",
    "SELECT secret_column FROM price_observations",
    "SELECT readfile('/etc/passwd') FROM price_observations",
    "SELECT * FROM information_schema.tables",
    "SELECT * FROM price_observations UNION SELECT * FROM pipeline_runs",
    "SELECT * FROM price_observations; DROP TABLE price_observations",
])
def test_ast_blocks_bypasses(validator, sql):
    with pytest.raises(SQLSecurityError): validator.validate(sql)

def test_ast_allows_alias_subquery_cte_and_explicit_join(validator):
    validator.validate("SELECT p.product FROM price_observations AS p WHERE p.price > 0")
    validator.validate("WITH x AS (SELECT model FROM price_observations) SELECT model FROM x")
    validator.validate("SELECT x.product FROM (SELECT product FROM price_observations) AS x")
    validator.validate("SELECT p.run_id FROM pipeline_runs p JOIN data_quality_results q ON p.run_id=q.run_id")

def test_ast_caps_limit_and_rejects_dynamic_limit(validator):
    assert "LIMIT 20" in validator.validate("SELECT product FROM price_observations LIMIT 999").sql
    with pytest.raises(SQLSecurityError): validator.validate("SELECT product FROM price_observations LIMIT :limit")

@pytest.mark.parametrize("sql", [
    "WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x) SELECT * FROM x",
    "WITH x AS (SELECT product FROM price_observations) SELECT x.price FROM x",
    "SELECT error_message FROM price_observations",
    "SELECT ghost.* FROM price_observations AS p",
    "SELECT p.product FROM price_observations p CROSS JOIN pipeline_runs r",
    "SELECT p.run_id FROM pipeline_runs p JOIN data_quality_results q ON p.id=q.id",
])
def test_ast_blocks_scope_relation_and_recursive_bypasses(validator, sql):
    with pytest.raises(SQLSecurityError):
        validator.validate(sql)
