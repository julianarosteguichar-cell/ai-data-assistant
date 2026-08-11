from __future__ import annotations

from typing import Any

from ai_data_assistant.models import BusinessInsight, ExecutiveSummary, QueryPlan, QueryResult
from .related import related_queries


def _finding(title: str, statement: str, metric: str | None, count: int,
             category: str = "fact", severity: str = "info",
             confidence: float = 1.0, limitation: str | None = None) -> BusinessInsight:
    return BusinessInsight(
        title=title, category=category, statement=statement, supporting_metric=metric,
        severity=severity, confidence=confidence, evidence_count=count, limitation=limitation,
    )


def _number(value: Any) -> float:
    return float(value or 0)


def build_executive_summary(plan: QueryPlan, result: QueryResult, summary: str,
                            warnings: list[str]) -> ExecutiveSummary:
    if not result.rows:
        return ExecutiveSummary(
            headline=summary,
            warnings=list(dict.fromkeys(warnings)),
            limitations=["No existen filas para calcular hallazgos adicionales."],
            recommended_followups=related_queries(plan.intent),
        )

    rows = result.rows
    findings = [_finding("Hallazgo principal", summary, None, result.row_count)]
    limitations: list[str] = []
    confidence = 1.0
    observation_counts = [
        int(row["observations"] or 0) for row in rows if row.get("observations") is not None
    ]
    evidence = sum(observation_counts) if observation_counts else result.row_count
    if observation_counts and min(observation_counts) < plan.minimum_observations:
        confidence = 0.55
        limitations.append(
            f"Parte del resultado no alcanza el mínimo de {plan.minimum_observations} observaciones."
        )

    if plan.intent == "price_evolution" and len(rows) >= 2:
        first, last = rows[0], rows[-1]
        first_price, last_price = _number(first.get("average_price")), _number(last.get("average_price"))
        if first_price:
            change = 100 * (last_price - first_price) / first_price
            direction = "aumentó" if change >= 0 else "disminuyó"
            findings.append(_finding(
                "Tendencia del período",
                f"El precio promedio {direction} {abs(change):.2f}% entre {first.get('period')} y {last.get('period')}.",
                "percentage_change", evidence, "interpretation",
                "positive" if change >= 0 else "warning", confidence,
            ))

    comparison_metric = next(
        (metric for metric in ("average_price", "price", "percentage_change",
                               "coefficient_variation", "price_range", "affected_records",
                               "products", "runs") if any(row.get(metric) is not None for row in rows)),
        None,
    )
    if comparison_metric and len(rows) >= 2:
        comparable = [row for row in rows if row.get(comparison_metric) is not None]
        high, low = max(comparable, key=lambda row: _number(row[comparison_metric])), min(
            comparable, key=lambda row: _number(row[comparison_metric])
        )
        dimension = next(
            (name for name in ("product", "model", "brand", "category", "retailer",
                               "severity", "status", "period") if high.get(name) is not None),
            "resultado",
        )
        findings.append(_finding(
            "Máximo observado",
            f"{high.get(dimension, 'El resultado')} presenta el mayor valor de {comparison_metric}: "
            f"{_number(high[comparison_metric]):.2f}.",
            comparison_metric, evidence, "fact", "positive", confidence,
        ))
        if high is not low and len(findings) < 5:
            findings.append(_finding(
                "Mínimo observado",
                f"{low.get(dimension, 'El resultado')} presenta el menor valor de {comparison_metric}: "
                f"{_number(low[comparison_metric]):.2f}.",
                comparison_metric, evidence, "fact", "info", confidence,
            ))

    if plan.intent == "cheapest_retailer":
        findings.append(_finding(
            "Cobertura comparable",
            f"La comparación utiliza {result.row_count} modelos presentes en al menos dos retailers.",
            "retailers", result.row_count, "interpretation", "info", confidence,
        ))
    elif plan.intent in {"general_summary", "product_count", "product_search"}:
        findings.append(_finding(
            "Cobertura de datos",
            f"El análisis se apoya en {evidence} registro(s) de evidencia.",
            "observations", evidence, "fact", "info", confidence,
        ))
    if plan.intent == "product_count" and any(
        dimension in plan.dimensions for dimension in ("brand", "category")
    ):
        total_products = sum(int(row.get("products") or 0) for row in rows)
        if total_products:
            top = max(rows, key=lambda row: int(row.get("products") or 0))
            dimension = "brand" if "brand" in plan.dimensions else "category"
            share = 100 * int(top.get("products") or 0) / total_products
            findings.append(_finding(
                "Concentración del catálogo",
                f"{top.get(dimension)} concentra {share:.2f}% de los productos contabilizados por grupo.",
                "products", total_products, "interpretation", "info", confidence,
            ))
    currencies = {str(row["currency"]) for row in rows if row.get("currency")}
    if len(currencies) == 1 and len(findings) < 5:
        currency = next(iter(currencies))
        findings.append(_finding(
            "Cobertura monetaria",
            f"Todos los valores comparados están expresados en {currency}; no se mezclaron monedas.",
            "currency", evidence, "fact", "info", confidence,
        ))

    findings = findings[:5]
    if len(findings) < 2:
        findings.append(_finding(
            "Cobertura del resultado",
            f"La consulta devolvió {result.row_count} fila(s) calculadas.",
            "row_count", result.row_count, "fact", "info", confidence,
        ))
    return ExecutiveSummary(
        headline=summary,
        key_findings=findings,
        warnings=list(dict.fromkeys(warnings)),
        limitations=list(dict.fromkeys(limitations)),
        recommended_followups=related_queries(plan.intent),
    )
