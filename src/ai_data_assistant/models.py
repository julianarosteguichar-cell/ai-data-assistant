from datetime import date
from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator, model_validator

IntentName = Literal["general_summary", "price_ranking", "average_price", "price_evolution",
                     "retailer_comparison", "brand_comparison", "category_comparison", "pipeline_status",
                     "price_change", "price_volatility", "data_quality", "product_search", "product_count",
                     "cheapest_retailer", "price_dispersion", "pipeline_failures"]
InsightCategory = Literal["fact", "interpretation", "warning", "limitation"]
InsightSeverity = Literal["info", "positive", "warning", "critical"]

class DateRange(BaseModel):
    start: date | None = None
    end: date | None = None
    label: str = "todo el histórico"

    @model_validator(mode="after")
    def validate_order(self):
        if self.start and self.end and self.start > self.end:
            raise ValueError("La fecha inicial no puede ser posterior a la final")
        return self

class QueryFilters(BaseModel):
    brand: str | None = None
    category: str | None = None
    retailer: str | None = None
    currency: str = "USD"
    product: str | None = None
    model: str | None = None
    run_id: str | None = None
    min_price: float | None = Field(default=None, ge=0)
    max_price: float | None = Field(default=None, ge=0)
    limit: int = Field(default=10, ge=1, le=1000)

    @field_validator("brand", "category", "retailer", "product", "model", "run_id")
    @classmethod
    def normalize_text_filter(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value or len(value) > 200:
            raise ValueError("Filtro de texto vacío o demasiado extenso")
        return value

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        value = value.strip().upper()
        if len(value) != 3 or not value.isalpha():
            raise ValueError("currency debe ser un código ISO de tres letras")
        return value

    @model_validator(mode="after")
    def validate_price_range(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price no puede ser mayor que max_price")
        return self

class QueryPlan(BaseModel):
    intent: IntentName
    normalized_question: str
    required_tables: list[str]
    filters: QueryFilters = Field(default_factory=QueryFilters)
    metrics: list[str] = Field(default_factory=list)
    dimensions: list[str] = Field(default_factory=list)
    grouping: list[str] = Field(default_factory=list)
    ordering: list[str] = Field(default_factory=list)
    date_range: DateRange = Field(default_factory=DateRange)
    proposed_sql: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    result_limit: int = Field(default=1000, ge=1, le=10_000)
    comparison_identity: Literal["model", "external_product_id"] | None = None
    minimum_observations: int = Field(default=1, ge=1, le=1000)
    chart_type: Literal["none", "table", "bar", "horizontal_bar", "line", "kpi", "scatter", "box"] = "table"
    explanation_strategy: str = "Resumir únicamente valores calculados"
    confidence: float = Field(default=1.0, ge=0, le=1)
    warnings: list[str] = Field(default_factory=list)
    provider: str = "deterministic"
    requested_provider: str = "deterministic"
    fallback_used: bool = False
    fallback_reason: str | None = None

    @model_validator(mode="after")
    def validate_plan_consistency(self):
        from ai_data_assistant.schema import ALLOWED_TABLES, METRIC_CATALOG

        if not self.required_tables:
            raise ValueError("required_tables no puede estar vacío")
        unknown_tables = set(self.required_tables) - set(ALLOWED_TABLES)
        if unknown_tables:
            raise ValueError(f"Tabla no autorizada: {sorted(unknown_tables)[0]}")
        unknown_metrics = set(self.metrics) - set(METRIC_CATALOG)
        if unknown_metrics:
            raise ValueError(f"Métrica no autorizada: {sorted(unknown_metrics)[0]}")
        for metric_name in self.metrics:
            required = set(METRIC_CATALOG[metric_name].tables)
            if not required <= set(self.required_tables):
                raise ValueError(f"Las tablas requeridas no cubren la métrica {metric_name}")
        allowed_dimensions = {
            "brand", "category", "currency", "error_type", "model", "period",
            "product", "result", "retailer", "run_id", "severity", "source", "status",
        }
        unknown_dimensions = (set(self.dimensions) | set(self.grouping)) - allowed_dimensions
        if unknown_dimensions:
            raise ValueError(f"Dimensión no autorizada: {sorted(unknown_dimensions)[0]}")
        if not set(self.grouping) <= set(self.dimensions):
            raise ValueError("grouping debe ser un subconjunto de dimensions")
        orderable = allowed_dimensions | set(METRIC_CATALOG) | {
            "absolute_change", "affected_records", "average_price", "checks",
            "first_price", "last_price", "median_price", "percentage_change",
            "observed_at", "price", "price_range", "retailer_price", "runs", "started_at",
        }
        for ordering in self.ordering:
            parts = ordering.lower().split()
            if not parts or parts[0] not in orderable or len(parts) > 2 or (
                len(parts) == 2 and parts[1] not in {"asc", "desc"}
            ):
                raise ValueError(f"Ordenamiento no autorizado: {ordering}")
        if self.result_limit < self.filters.limit:
            raise ValueError("result_limit no puede ser menor que filters.limit")
        charts_by_intent = {
            "general_summary": {"kpi", "table"},
            "price_ranking": {"horizontal_bar", "bar", "table"},
            "average_price": {"kpi", "bar", "table"},
            "price_evolution": {"line", "table"},
            "retailer_comparison": {"bar", "table"},
            "brand_comparison": {"bar", "table"},
            "category_comparison": {"bar", "table"},
            "pipeline_status": {"bar", "table"},
            "price_change": {"bar", "table"},
            "price_volatility": {"scatter", "box", "table"},
            "data_quality": {"bar", "table"},
            "product_search": {"table"},
            "product_count": {"bar", "table"},
            "cheapest_retailer": {"bar", "table"},
            "price_dispersion": {"box", "table"},
            "pipeline_failures": {"bar", "table"},
        }
        if self.chart_type not in charts_by_intent[self.intent]:
            raise ValueError(f"Gráfico no autorizado para {self.intent}: {self.chart_type}")
        if self.fallback_used and not self.fallback_reason:
            raise ValueError("fallback_reason es obligatorio cuando fallback_used es verdadero")
        return self

class QueryResult(BaseModel):
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    execution_ms: float
    truncated: bool = False

class BusinessInsight(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    category: InsightCategory
    statement: str = Field(min_length=1, max_length=600)
    supporting_metric: str | None = Field(default=None, max_length=100)
    severity: InsightSeverity = "info"
    confidence: float = Field(default=1.0, ge=0, le=1)
    evidence_count: int = Field(default=0, ge=0)
    limitation: str | None = Field(default=None, max_length=400)

class RelatedQuery(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    question: str = Field(min_length=1, max_length=300)
    intent: IntentName

class ExecutiveSummary(BaseModel):
    headline: str = Field(min_length=1, max_length=300)
    key_findings: list[BusinessInsight] = Field(default_factory=list, max_length=5)
    warnings: list[str] = Field(default_factory=list, max_length=10)
    limitations: list[str] = Field(default_factory=list, max_length=10)
    recommended_followups: list[RelatedQuery] = Field(default_factory=list, max_length=4)

class AnalysisResponse(BaseModel):
    question: str
    plan: QueryPlan
    result: QueryResult
    summary: str
    kpis: dict[str, str | int | float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    explanation_sections: dict[str, list[str]] = Field(default_factory=dict)
    executive_summary: ExecutiveSummary | None = None
    history_query_id: str | None = None
