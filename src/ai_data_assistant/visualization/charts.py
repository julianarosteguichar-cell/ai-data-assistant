import pandas as pd
import plotly.express as px

def build_chart(plan, rows):
    if not rows or plan.chart_type in ("none","table","kpi"): return None
    frame = pd.DataFrame(rows)
    currencies = sorted(str(value) for value in frame.get("currency", pd.Series(dtype=str)).dropna().unique())
    if len(currencies) > 1:
        return None
    observations = int(frame["observations"].sum()) if "observations" in frame else len(frame)
    filter_values = [
        str(value) for key, value in plan.filters.model_dump().items()
        if key not in {"limit", "currency"} and value not in (None, "")
    ]
    details = [plan.date_range.label]
    if currencies:
        details.append(currencies[0])
    details.append(f"{observations} observaciones")
    if filter_values:
        details.append("filtros: " + ", ".join(filter_values[:3]))
    title_suffix = " · " + " · ".join(details)
    if plan.chart_type == "line" and {"period","average_price"} <= set(frame.columns):
        return px.line(frame, x="period", y="average_price", markers=True, title="Evolución del precio promedio" + title_suffix)
    if plan.chart_type == "scatter" and {"average_price","coefficient_variation","observations"} <= set(frame.columns):
        return px.scatter(frame, x="average_price", y="coefficient_variation", size="observations", hover_name="product", title="Volatilidad de precios" + title_suffix)
    if plan.chart_type == "box" and {"product","average_price"} <= set(frame.columns):
        return px.box(frame, x="product", y="average_price", points="all", title="Dispersión resumida por producto" + title_suffix)
    if plan.intent == "price_change" and {"product","percentage_change"} <= set(frame.columns):
        return px.bar(frame, x="product", y="percentage_change", color="percentage_change", title="Variación porcentual" + title_suffix)
    if plan.intent == "pipeline_failures" and "status" in frame:
        return px.histogram(frame, x="status", color="error_type" if "error_type" in frame else None,
                            title="Ejecuciones fallidas o parciales" + title_suffix)
    if plan.chart_type == "horizontal_bar" and {"product","price"} <= set(frame.columns):
        return px.bar(frame, x="price", y="product", color="retailer", orientation="h", title="Ranking de precios" + title_suffix)
    dimension = next((x for x in ("retailer","brand","category","severity","status") if x in frame.columns), None)
    metric = next((x for x in ("average_price","affected_records","runs","products") if x in frame.columns), None)
    if dimension and metric: return px.bar(frame, x=dimension, y=metric, color=dimension, title=f"{metric} por {dimension}" + title_suffix)
    return None
