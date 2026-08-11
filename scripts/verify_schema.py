from ai_data_assistant.config import get_settings
from ai_data_assistant.database import ReadOnlyDatabase

if __name__ == "__main__":
    settings = get_settings()
    db = ReadOnlyDatabase(settings.resolved_database_url(), settings.max_query_rows, settings.query_timeout_seconds)
    print(db.inspect_authorized_schema())
    db.close()
