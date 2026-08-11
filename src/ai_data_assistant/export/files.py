from io import BytesIO
import json
import pandas as pd
from ai_data_assistant.history.repository import safe_message


def _safe_cell(value):
    if isinstance(value, (dict, list, tuple)):
        value = json.dumps(value, ensure_ascii=False, default=str)
    if isinstance(value, str):
        value = safe_message(value)
        if value.startswith(("=", "+", "-", "@")):
            value = "'" + value
    return value


def _safe_frame(rows):
    frame = pd.DataFrame(rows)
    return frame.map(_safe_cell) if not frame.empty else frame

def to_csv(response) -> bytes:
    return pd.DataFrame(response.result.rows).to_csv(index=False).encode("utf-8-sig")

def to_excel(response) -> bytes:
    executive = response.executive_summary
    findings = [item.model_dump(mode="json") for item in executive.key_findings] if executive else []
    plan_data = response.plan.model_dump(mode="json")
    plan_rows = [{"campo": key, "valor": _safe_cell(value)} for key, value in plan_data.items()]
    warning_rows = [{"advertencia": warning} for warning in (
        executive.warnings if executive else response.warnings
    )]
    limitation_rows = [{"limitación": limitation} for limitation in (
        executive.limitations if executive else response.explanation_sections.get("limitaciones", [])
    )]
    followups = [item.model_dump(mode="json") for item in executive.recommended_followups] if executive else []
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        _safe_frame([{"pregunta": response.question,
                      "titular": executive.headline if executive else response.summary,
                      "resumen": response.summary,
                      "seguimientos": "; ".join(item["label"] for item in followups)}]).to_excel(
            writer, sheet_name="Resumen ejecutivo", index=False
        )
        _safe_frame(findings).to_excel(writer, sheet_name="Hallazgos", index=False)
        _safe_frame(response.result.rows).to_excel(writer, sheet_name="Resultados", index=False)
        _safe_frame([response.plan.filters.model_dump(mode="json")]).to_excel(writer, sheet_name="Filtros", index=False)
        _safe_frame(plan_rows).to_excel(writer, sheet_name="QueryPlan", index=False)
        _safe_frame([{"intent": response.plan.intent, "provider_solicitado": response.plan.requested_provider,
                       "provider_usado": response.plan.provider, "fallback": response.plan.fallback_used,
                       "periodo": response.plan.date_range.label, "filas": response.result.row_count,
                       "execution_ms": response.result.execution_ms,
                       "confidence": response.plan.confidence}]).to_excel(writer, sheet_name="Metadatos", index=False)
        _safe_frame(warning_rows).to_excel(writer, sheet_name="Advertencias", index=False)
        _safe_frame(limitation_rows).to_excel(writer, sheet_name="Limitaciones", index=False)
    return output.getvalue()
