import pytest
from ai_data_assistant.sql import SQLSecurityError, SQLValidator

@pytest.fixture
def validator(): return SQLValidator(max_rows=25)

@pytest.mark.parametrize("sql", ["INSERT INTO price_observations(id) VALUES (1)",
    "UPDATE price_observations SET price=0", "DELETE FROM price_observations",
    "DROP TABLE price_observations", "PRAGMA table_info(price_observations)",
    "SELECT load_extension('unsafe') FROM price_observations"])
def test_blocks_writes_and_admin(validator, sql):
    with pytest.raises(SQLSecurityError): validator.validate(sql)

def test_blocks_multiple_statements_and_comments(validator):
    with pytest.raises(SQLSecurityError): validator.validate("SELECT * FROM price_observations; SELECT 1")
    with pytest.raises(SQLSecurityError): validator.validate("SELECT * FROM price_observations -- bypass")

def test_blocks_unknown_table(validator):
    with pytest.raises(SQLSecurityError): validator.validate("SELECT * FROM users")

@pytest.mark.parametrize("sql", [
    "SELECT * FROM main.price_observations",
    "SELECT * FROM price_observations, sqlite_master",
    "SELECT price_observations.private_note FROM price_observations",
])
def test_blocks_cross_schema_implicit_joins_and_unknown_qualified_columns(validator, sql):
    with pytest.raises(SQLSecurityError): validator.validate(sql)

def test_adds_and_caps_limit(validator):
    assert validator.validate("SELECT * FROM price_observations").sql.endswith("LIMIT 25")
    assert validator.validate("SELECT * FROM price_observations LIMIT 500").sql.endswith("LIMIT 25")

def test_allows_select_and_cte(validator):
    validator.validate("SELECT brand, AVG(price) FROM price_observations GROUP BY brand")
    validator.validate("WITH x AS (SELECT brand FROM price_observations) SELECT * FROM x")
