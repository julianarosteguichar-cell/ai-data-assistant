from pathlib import Path
import pytest
from ai_data_assistant.database.demo import create_demo_database

@pytest.fixture
def demo_path(tmp_path: Path) -> Path:
    return create_demo_database(tmp_path / "demo.db")
