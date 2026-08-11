from dataclasses import dataclass

@dataclass(frozen=True)
class MetricDefinition:
    name: str
    description: str
    tables: tuple[str, ...]
    columns: tuple[str, ...]
    sql_expression: str
    dimensions: tuple[str, ...]
    filters: tuple[str, ...]
    unit: str
    format: str
    minimum_observations: int = 1
    warning: str | None = None

PRICE_DIMS = ("product", "model", "brand", "category", "retailer", "currency", "period")
PRICE_FILTERS = ("product", "model", "brand", "category", "retailer", "currency", "date_range", "price_range")

METRIC_CATALOG = {
    "minimum_price": MetricDefinition("minimum_price", "Precio mínimo observado", ("price_observations",), ("price",), "MIN(price)", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f"),
    "maximum_price": MetricDefinition("maximum_price", "Precio máximo observado", ("price_observations",), ("price",), "MAX(price)", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f"),
    "average_price": MetricDefinition("average_price", "Precio promedio", ("price_observations",), ("price",), "AVG(price)", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f"),
    "median_price": MetricDefinition("median_price", "Mediana de precios", ("price_observations",), ("price",), "MEDIAN_INTERNAL", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f", 2),
    "observations": MetricDefinition("observations", "Cantidad de observaciones", ("price_observations",), ("id",), "COUNT(*)", PRICE_DIMS, PRICE_FILTERS, "count", "d"),
    "products": MetricDefinition("products", "Cantidad de productos", ("price_observations",), ("product",), "COUNT(DISTINCT product)", PRICE_DIMS, PRICE_FILTERS, "count", "d"),
    "models": MetricDefinition("models", "Cantidad de modelos", ("price_observations",), ("model",), "COUNT(DISTINCT model)", PRICE_DIMS, PRICE_FILTERS, "count", "d"),
    "absolute_change": MetricDefinition("absolute_change", "Cambio absoluto entre primer y último precio", ("price_observations",), ("price", "observed_at"), "last_price-first_price", ("product", "model"), PRICE_FILTERS, "currency", ".2f", 2),
    "percentage_change": MetricDefinition("percentage_change", "Cambio porcentual", ("price_observations",), ("price", "observed_at"), "100*(last_price-first_price)/NULLIF(first_price,0)", ("product", "model"), PRICE_FILTERS, "percent", ".2f", 2),
    "standard_deviation": MetricDefinition("standard_deviation", "Desviación estándar poblacional", ("price_observations",), ("price",), "SQRT(AVG(price*price)-AVG(price)*AVG(price))", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f", 3),
    "price_range": MetricDefinition("price_range", "Rango entre máximo y mínimo", ("price_observations",), ("price",), "MAX(price)-MIN(price)", PRICE_DIMS, PRICE_FILTERS, "currency", ".2f", 2),
    "coefficient_variation": MetricDefinition("coefficient_variation", "Coeficiente de variación", ("price_observations",), ("price",), "100*stddev/NULLIF(AVG(price),0)", PRICE_DIMS, PRICE_FILTERS, "percent", ".2f", 3),
    "retailers": MetricDefinition("retailers", "Cantidad de retailers", ("price_observations",), ("retailer",), "COUNT(DISTINCT retailer)", ("product", "model"), PRICE_FILTERS, "count", "d"),
    "rejection_rate": MetricDefinition("rejection_rate", "Tasa de registros rechazados", ("pipeline_runs",), ("records_rejected", "records_received"), "100*SUM(records_rejected)/NULLIF(SUM(records_received),0)", ("status", "source"), ("date_range", "source"), "percent", ".2f"),
    "duplicate_rate": MetricDefinition("duplicate_rate", "Tasa de duplicados", ("pipeline_runs",), ("records_duplicated", "records_received"), "100*SUM(records_duplicated)/NULLIF(SUM(records_received),0)", ("status", "source"), ("date_range", "source"), "percent", ".2f"),
    "pipeline_success_rate": MetricDefinition("pipeline_success_rate", "Tasa de pipelines exitosos", ("pipeline_runs",), ("status",), "100*SUM(CASE WHEN status='success' THEN 1 ELSE 0 END)/COUNT(*)", ("source",), ("date_range", "source"), "percent", ".2f"),
    "quality_issue_rate": MetricDefinition("quality_issue_rate", "Tasa de controles con problemas", ("data_quality_results",), ("result",), "100*SUM(CASE WHEN result!='passed' THEN 1 ELSE 0 END)/COUNT(*)", ("severity", "result"), ("date_range", "run_id"), "percent", ".2f"),
}

def validate_metric_names(names: list[str]) -> None:
    unknown = set(names) - set(METRIC_CATALOG)
    if unknown:
        raise ValueError(f"Métrica no autorizada: {sorted(unknown)[0]}")
