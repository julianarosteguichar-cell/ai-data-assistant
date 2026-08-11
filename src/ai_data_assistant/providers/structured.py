from __future__ import annotations
import json
import re
from pydantic import BaseModel, ConfigDict, Field
from ai_data_assistant.models import IntentName, QueryFilters

class ProviderPlanProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: IntentName
    filters: QueryFilters = Field(default_factory=QueryFilters)
    metrics: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    required_tables: list[str] = Field(default_factory=list)
    chart_type: str = "table"
    confidence: float = Field(default=0.5, ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)

def extract_json_object(content: str, allow_repair: bool = True) -> dict:
    if not isinstance(content, str) or not content.strip(): raise ValueError("Respuesta JSON vacía")
    text = content.strip()
    if len(text) > 65_536:
        raise ValueError("Respuesta estructurada demasiado extensa")
    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", text, re.I | re.S)
    payload = fenced.group(1).strip() if fenced else text
    opening = payload.find("{")
    if opening < 0:
        raise ValueError("No se encontró un objeto JSON")
    if opening > 2_000:
        raise ValueError("Demasiado texto antes del objeto JSON")
    candidate = payload[opening:]
    decoder = json.JSONDecoder()
    try: value, consumed = decoder.raw_decode(candidate)
    except json.JSONDecodeError as original:
        if not allow_repair: raise ValueError("JSON inválido") from original
        repaired = re.sub(r",\s*([}\]])", r"\1", candidate)
        try: value, consumed = decoder.raw_decode(repaired)
        except json.JSONDecodeError as exc: raise ValueError("JSON inválido después de una reparación segura") from exc
        candidate = repaired
    if not isinstance(value, dict): raise ValueError("La respuesta debe ser un objeto JSON")
    if len(candidate[consumed:].strip()) > 2_000:
        raise ValueError("Demasiado texto después del objeto JSON")
    return value
