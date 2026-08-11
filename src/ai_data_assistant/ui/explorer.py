from __future__ import annotations

from ai_data_assistant.models import QueryPlan
from ai_data_assistant.schema import METRIC_CATALOG


def validate_explorer_selection(plan: QueryPlan, metric: str,
                                dimension: str | None = None) -> list[str]:
    errors = []
    definition = METRIC_CATALOG.get(metric)
    if definition is None:
        return [f"La métrica {metric!r} no está autorizada."]
    if metric not in plan.metrics:
        errors.append(f"La intención {plan.intent} no calcula la métrica {metric}.")
    if not set(definition.tables) <= set(plan.required_tables):
        errors.append("La métrica requiere tablas que no forman parte del plan.")
    if dimension:
        if dimension not in definition.dimensions:
            errors.append(f"La métrica {metric} no es compatible con la dimensión {dimension}.")
        if dimension not in plan.dimensions:
            errors.append(f"La intención {plan.intent} no produce la dimensión {dimension}.")
    return errors
