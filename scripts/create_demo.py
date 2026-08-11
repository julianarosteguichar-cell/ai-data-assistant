from pathlib import Path
from ai_data_assistant.database.demo import create_demo_database

if __name__ == "__main__":
    path = create_demo_database(Path("database/assistant_demo.db"))
    print(f"Base demo creada: {path} ({path.stat().st_size} bytes)")
