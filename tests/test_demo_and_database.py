from sqlalchemy import text
from sqlalchemy.exc import DatabaseError, OperationalError
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.database.demo import create_demo_database

def test_demo_is_reproducible(tmp_path):
    a = create_demo_database(tmp_path / "a.db"); b = create_demo_database(tmp_path / "b.db")
    db_a = ReadOnlyDatabase(f"sqlite:///{a}"); db_b = ReadOnlyDatabase(f"sqlite:///{b}")
    sql = "SELECT product, retailer, price, observed_at FROM price_observations ORDER BY id"
    assert db_a.execute(sql).rows == db_b.execute(sql).rows
    periods = db_a.execute("SELECT DISTINCT substr(observed_at, 1, 7) AS period FROM price_observations ORDER BY period")
    assert periods.row_count == 9
    assert db_a.execute("SELECT COUNT(*) AS count FROM price_observations").rows[0]["count"] == 163
    assert db_a.execute("SELECT COUNT(*) AS count FROM price_observations WHERE model = 'S1'").rows[0]["count"] == 1

def test_connectivity_schema_and_execution(demo_path):
    db = ReadOnlyDatabase(f"sqlite:///{demo_path}", max_rows=5)
    assert db.check_connectivity()
    assert {"price_observations", "pipeline_runs", "data_quality_results"} <= set(db.inspect_authorized_schema())
    result = db.execute("SELECT product FROM price_observations ORDER BY id")
    assert result.row_count == 5 and result.truncated

def test_sqlite_connection_rejects_writes(demo_path):
    db = ReadOnlyDatabase(f"sqlite:///{demo_path}")
    try:
        with db.engine.begin() as conn: conn.execute(text("DELETE FROM price_observations"))
    except (DatabaseError, OperationalError): pass
    else: raise AssertionError("query_only no bloqueó la escritura")

def test_sqlite_file_is_opened_in_read_only_mode(demo_path):
    db = ReadOnlyDatabase(f"sqlite:///{demo_path}")
    with db.engine.connect() as conn:
        assert conn.execute(text("PRAGMA query_only")).scalar_one() == 1
        assert conn.execute(text("PRAGMA database_list")).one()[2] == str(demo_path)
