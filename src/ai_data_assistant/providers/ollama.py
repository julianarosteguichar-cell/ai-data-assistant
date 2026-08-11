from __future__ import annotations
import json
import hashlib
import logging
import time
from pydantic import ValidationError
from urllib.error import URLError
from urllib.request import Request, urlopen
from ai_data_assistant.intents import DeterministicIntentEngine
from ai_data_assistant.schema import ALLOWED_TABLES, METRIC_CATALOG, SCHEMA_CONTRACT, validate_metric_names
from ai_data_assistant.schema.contract import SYNONYMS
from .base import AIProvider
from .structured import ProviderPlanProposal, extract_json_object

logger = logging.getLogger(__name__)

CHARTS_BY_INTENT = {
    "price_change":{"bar","table"}, "price_volatility":{"scatter","table"}, "price_dispersion":{"box","table"},
    "price_evolution":{"line","table"}, "data_quality":{"bar","table"}, "general_summary":{"kpi","table"},
    "pipeline_failures":{"bar","table"},
}

class OllamaProvider(AIProvider):
    name = "ollama"
    def __init__(self, base_url="http://localhost:11434", model="", timeout_seconds=60,
                 transport=None, fallback=None, minimum_confidence=0.55):
        self.base_url, self.model, self.timeout_seconds = base_url.rstrip("/"), model, timeout_seconds
        self.transport = transport or self._request
        self.fallback = fallback or DeterministicIntentEngine()
        self.minimum_confidence = minimum_confidence

    def _request(self, url: str, payload: dict, timeout: int) -> str:
        request = Request(url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type":"application/json"})
        with urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
        return body.get("response", "")

    def _fallback(self, question: str, reason: str, started: float | None = None, content_hash: str | None = None, error_type: str | None = None):
        logger.warning("ollama_fallback", extra={"context":{"provider":"ollama", "fallback":True, "reason":reason,
            "error_type":error_type, "duration_ms":round((time.perf_counter()-started)*1000,2) if started else 0,
            "content_hash":content_hash}})
        plan = self.fallback.plan(question)
        return plan.model_copy(update={"requested_provider":"ollama", "provider":"deterministic",
            "fallback_used":True, "fallback_reason":reason, "warnings":plan.warnings + [f"Fallback determinístico: {reason}"]})

    def plan(self, question: str):
        if not self.model: return self._fallback(question, "Ollama no está configurado")
        started, content_hash = time.perf_counter(), None
        prompt = {
            "question": question,
            "allowed_schema": SCHEMA_CONTRACT,
            "allowed_intents": self.fallback.catalog,
            "allowed_metrics": {
                name: {
                    "description": metric.description,
                    "tables": metric.tables,
                    "dimensions": metric.dimensions,
                    "unit": metric.unit,
                    "minimum_observations": metric.minimum_observations,
                }
                for name, metric in METRIC_CATALOG.items()
            },
            "synonyms": SYNONYMS,
            "security_rules": [
                "Return exactly one JSON object compatible with ProviderPlanProposal.",
                "Do not return or propose SQL.",
                "Use only names present in the supplied catalogs.",
                "Do not infer tables, columns, metrics, dimensions, or causes.",
            ],
            "minimal_examples": [
                {"question": "Resumen general", "intent": "general_summary", "confidence": 0.95},
                {"question": "Volatilidad de precios", "intent": "price_volatility",
                 "metrics": ["standard_deviation", "coefficient_variation"], "confidence": 0.9},
            ],
        }
        try:
            content = self.transport(f"{self.base_url}/api/generate",
                {"model":self.model, "prompt":json.dumps(prompt, ensure_ascii=False), "stream":False, "format":"json"},
                self.timeout_seconds)
            content_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
            proposal = ProviderPlanProposal.model_validate(extract_json_object(content))
            validate_metric_names(proposal.metrics)
            unknown_tables = set(proposal.required_tables) - set(ALLOWED_TABLES)
            if unknown_tables: raise ValueError(f"Tabla inventada: {sorted(unknown_tables)[0]}")
            if proposal.confidence < self.minimum_confidence: raise ValueError("confianza insuficiente")
            plan = self.fallback.plan(question, forced_intent=proposal.intent, filters=proposal.filters)
            if proposal.metrics and not set(proposal.metrics) <= set(plan.metrics):
                raise ValueError("métricas incompatibles con la intención")
            if proposal.required_tables and set(proposal.required_tables) != set(plan.required_tables):
                raise ValueError("tablas incompatibles con la intención")
            if proposal.dimensions and not set(proposal.dimensions) <= set(plan.dimensions):
                raise ValueError("dimensiones incompatibles con la intención")
            allowed_charts = CHARTS_BY_INTENT.get(proposal.intent, {plan.chart_type, "table"})
            chart = proposal.chart_type if proposal.chart_type in allowed_charts else plan.chart_type
            logger.info("ollama_plan_validated", extra={"context":{"provider":"ollama", "fallback":False,
                "duration_ms":round((time.perf_counter()-started)*1000,2), "content_hash":content_hash}})
            return plan.model_copy(update={"provider":"ollama", "requested_provider":"ollama", "confidence":proposal.confidence,
                "warnings":plan.warnings + proposal.warnings, "chart_type":chart})
        except Exception as exc:
            if isinstance(exc, (TimeoutError, URLError)): reason = "timeout o conexión no disponible"
            elif isinstance(exc, ValidationError): reason = "respuesta estructurada inválida"
            elif str(exc).startswith(("Métrica no autorizada", "Tabla inventada", "confianza insuficiente",
                                      "métricas incompatibles", "tablas incompatibles",
                                      "dimensiones incompatibles")): reason = str(exc)
            else: reason = "respuesta JSON o reglas inválidas"
            return self._fallback(question, reason, started, content_hash, type(exc).__name__)

    def check_availability(self) -> tuple[bool, str]:
        if not self.model: return False, "no configurado"
        try:
            request = Request(f"{self.base_url}/api/tags")
            with urlopen(request, timeout=min(self.timeout_seconds, 5)) as response: return response.status == 200, "disponible"
        except Exception: return False, "no disponible"
