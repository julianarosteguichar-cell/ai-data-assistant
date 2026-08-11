from __future__ import annotations

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from openpyxl import load_workbook

from ai_data_assistant.analysis import AnalysisService, related_queries
from ai_data_assistant.config import get_settings
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.export import to_excel
from ai_data_assistant.history import HistoryRepository
from ai_data_assistant.intents import DeterministicIntentEngine
from ai_data_assistant.providers import DeterministicProvider


def main() -> None:
    settings = get_settings()
    database = ReadOnlyDatabase(
        settings.resolved_database_url(),
        settings.max_query_rows,
        settings.query_timeout_seconds,
    )
    engine = DeterministicIntentEngine()
    try:
        untracked_service = AnalysisService(DeterministicProvider(), database)
        for intent, label in engine.catalog.items():
            plan = engine.plan(label, forced_intent=intent)
            checked = untracked_service.analyze(label, plan=plan)
            if not checked.executive_summary or len(checked.executive_summary.key_findings) < 2:
                raise AssertionError(f"{intent}: insights insuficientes")
        print("16 intenciones con insights: OK")
        with TemporaryDirectory() as directory:
            history = HistoryRepository(f"sqlite:///{Path(directory) / 'history.db'}")
            service = AnalysisService(DeterministicProvider(), database, history)
            response = service.analyze("Precio promedio por marca")
            if not response.executive_summary or len(response.executive_summary.key_findings) < 2:
                raise AssertionError("El resumen ejecutivo no contiene suficientes hallazgos")
            for intent in engine.catalog:
                suggestions = related_queries(intent)
                if not 2 <= len(suggestions) <= 4:
                    raise AssertionError(f"{intent}: cantidad inválida de consultas relacionadas")
                for suggestion in suggestions:
                    if engine.classify(suggestion.question) != suggestion.intent:
                        raise AssertionError(f"Sugerencia no ejecutable: {suggestion.question}")
            history.set_favorite(response.history_query_id, True)
            service.repeat(response.history_query_id)
            dashboard = history.usage_dashboard()
            if dashboard["total_queries"] != 2 or dashboard["favorite_queries"] != 1:
                raise AssertionError("Favoritos, repetición o dashboard inválidos")
            workbook = load_workbook(BytesIO(to_excel(response)), read_only=True)
            required = {"Resumen ejecutivo", "Hallazgos", "Resultados", "Filtros",
                        "QueryPlan", "Metadatos", "Advertencias", "Limitaciones"}
            if not required <= set(workbook.sheetnames):
                raise AssertionError("La exportación ejecutiva está incompleta")
            print("insights: OK")
            print("consultas relacionadas: OK")
            print("favoritos y repetición: OK")
            print("dashboard de uso: OK")
            print("exportación enriquecida: OK")
            history.close()
    finally:
        database.close()


if __name__ == "__main__":
    main()
