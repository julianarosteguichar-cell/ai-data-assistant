from __future__ import annotations
import json
from ai_data_assistant.models import AnalysisResponse, DateRange, QueryResult
from ai_data_assistant.models import QueryFilters
from ai_data_assistant.intents import DeterministicIntentEngine
from .insights import build_executive_summary

def explain(intent: str, result: QueryResult, minimum_observations: int = 1,
            date_range: DateRange | None = None) -> tuple[str, dict, dict[str, list[str]], list[str]]:
    sections = {"hechos": [], "comparaciones": [], "tendencias": [], "advertencias": [], "limitaciones": []}
    warnings = []
    if not result.rows:
        message = ("No existen productos comparables disponibles en al menos dos retailers."
                   if intent == "cheapest_retailer"
                   else "No hay datos suficientes para responder con los filtros y el período seleccionados.")
        sections["limitaciones"].append(message); return message, {}, sections, [message]
    first, kpis = result.rows[0], {}
    currencies = {r.get("currency") for r in result.rows if r.get("currency")}
    if len(currencies) > 1: warnings.append("Se detectaron varias monedas; no deben compararse entre sí.")
    low_samples = sum(1 for r in result.rows if r.get("observations") is not None
                      and int(r["observations"] or 0) < minimum_observations)
    if low_samples:
        warnings.append(f"{low_samples} resultado(s) no alcanzan el mínimo de {minimum_observations} observaciones.")
    null_values = sum(value is None for row in result.rows for value in row.values())
    if null_values:
        warnings.append(f"El resultado contiene {null_values} valor(es) nulo(s).")
    high_dispersion = sum(
        1 for row in result.rows
        if row.get("coefficient_variation") is not None
        and float(row["coefficient_variation"]) >= 30
    )
    if high_dispersion:
        warnings.append(f"{high_dispersion} resultado(s) presentan alta dispersión (coeficiente de variación ≥ 30%).")
    if intent == "price_evolution" and date_range and date_range.start and date_range.end:
        periods = sorted(str(row["period"]) for row in result.rows if row.get("period"))
        if periods and (periods[0] > date_range.start.strftime("%Y-%m")
                        or periods[-1] < date_range.end.strftime("%Y-%m")):
            warnings.append("El período solicitado está incompleto en los datos disponibles.")
    if intent == "general_summary":
        kpis = {k:first[k] for k in ("observations","products","brands","retailers","average_price")}
        summary = f"Se analizaron {first['observations']} observaciones de {first['products']} productos. El precio promedio calculado es USD {first['average_price']:.2f}."
        sections["hechos"].append(summary)
    elif intent in ("price_ranking", "product_search"):
        summary = f"El primer resultado es {first['product']} en {first['retailer']} con {first['currency']} {first['price']:.2f}."
        kpis = {"resultados":result.row_count}; sections["hechos"].append(summary)
    elif intent == "pipeline_status":
        total = sum(int(r["runs"] or 0) for r in result.rows); success = next((int(r["runs"]) for r in result.rows if r["status"] == "success"), 0)
        summary = f"Se registraron {total} ejecuciones; {success} finalizaron correctamente."
        kpis = {"ejecuciones":total,"exitosas":success}; sections["hechos"].append(summary)
    elif intent == "pipeline_failures":
        summary = f"Se encontraron {result.row_count} ejecuciones fallidas o parciales. Los mensajes de error no se exponen."
        kpis = {"fallos_o_parciales":result.row_count}; sections["hechos"].append(summary)
    elif intent == "price_change":
        summary = f"{first['product']} cambió {first['percentage_change']:.2f}% ({first['currency']} {first['absolute_change']:.2f}) entre su primera y última observación."
        kpis = {"variación_porcentual":first["percentage_change"],"observaciones":first["observations"]}; sections["tendencias"].append(summary)
    elif intent == "price_volatility":
        summary = f"{first['product']} presenta el mayor coeficiente de variación: {first['coefficient_variation']:.2f}% sobre {first['observations']} observaciones."
        kpis = {"coeficiente_variación":first["coefficient_variation"],"desviación":first["standard_deviation"]}; sections["comparaciones"].append(summary)
    elif intent == "data_quality":
        affected = sum(int(r["affected_records"] or 0) for r in result.rows)
        summary = f"Los controles de calidad reportan {affected} registros afectados en {sum(int(r['checks']) for r in result.rows)} controles."
        kpis = {"afectados":affected}; sections["hechos"].append(summary)
    elif intent == "cheapest_retailer":
        summary = f"La comparación usa {result.row_count} modelos disponibles en al menos dos retailers; {first['retailer']} es el más barato para {first['model']}."
        kpis = {"modelos_comparables":result.row_count}; sections["comparaciones"].append(summary)
    elif intent == "price_dispersion":
        summary = f"{first['product']} tiene el mayor rango observado: {first['currency']} {first['price_range']:.2f}, con mediana {first['median_price']:.2f}."
        kpis = {"rango":first["price_range"],"retailers":first["retailers"]}; sections["comparaciones"].append(summary)
    elif intent == "product_count":
        summary = f"El primer grupo contiene {first['products']} productos, {first['models']} modelos y {first['observations']} observaciones."
        kpis = {"grupos":result.row_count}; sections["hechos"].append(summary)
    else:
        valid = [r for r in result.rows if r.get("average_price") is not None]
        if valid:
            low = min(valid, key=lambda r:r["average_price"]); dimension = next((d for d in low if d not in ("average_price","observations","currency")), "resultado")
            summary = f"El menor precio promedio corresponde a {low.get(dimension)}: {low.get('currency','USD')} {low['average_price']:.2f}."
            kpis = {"grupos":len(valid)}; sections["comparaciones"].append(summary)
        else: summary = f"La consulta devolvió {result.row_count} filas calculadas."; sections["hechos"].append(summary)
    sections["advertencias"].extend(warnings)
    return summary, kpis, sections, warnings

class AnalysisService:
    def __init__(self, provider, database, history=None): self.provider, self.database, self.history = provider, database, history
    def analyze(self, question: str, plan=None, repeated_from_query_id: str | None = None) -> AnalysisResponse:
        plan = plan or self.provider.plan(question)
        try:
            result = self.database.execute(plan.proposed_sql, plan.parameters)
            summary, kpis, sections, automatic = explain(
                plan.intent, result, plan.minimum_observations, plan.date_range
            )
            warnings = plan.warnings + automatic + (["Resultado limitado"] if result.truncated else [])
            response = AnalysisResponse(question=question, plan=plan, result=result, summary=summary, kpis=kpis,
                warnings=list(dict.fromkeys(warnings)), explanation_sections=sections)
            response.executive_summary = build_executive_summary(
                plan, result, summary, response.warnings
            )
            if self.history:
                response.history_query_id = self.history.record(
                    response, "success", repeated_from_query_id=repeated_from_query_id
                )
            return response
        except Exception as exc:
            if self.history: self.history.record_error(question, plan, exc)
            raise

    def repeat(self, query_id: str) -> AnalysisResponse:
        if not self.history:
            raise ValueError("El historial no está disponible")
        stored = self.history.get_query(query_id)
        if not stored:
            raise ValueError("La consulta original no existe")
        filters = QueryFilters.model_validate(json.loads(stored.get("filters_json") or "{}"))
        planning_question = stored["original_question"]
        if stored.get("date_from") and stored.get("date_to"):
            planning_question += f" desde {stored['date_from']} hasta {stored['date_to']}"
        elif stored.get("date_from"):
            planning_question += f" desde {stored['date_from']}"
        elif stored.get("date_to"):
            planning_question += f" hasta {stored['date_to']}"
        engine = getattr(self.provider, "engine", None)
        if engine is None:
            engine = getattr(self.provider, "fallback", None)
        if not isinstance(engine, DeterministicIntentEngine):
            engine = DeterministicIntentEngine()
        plan = engine.plan(
            planning_question, forced_intent=stored["intent"], filters=filters
        )
        return self.analyze(
            stored["original_question"], plan=plan, repeated_from_query_id=query_id
        )
