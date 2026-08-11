from __future__ import annotations
import re
import unicodedata
from ai_data_assistant.models import QueryFilters, QueryPlan
from .dates import extract_date_range

BRANDS = ["Nova", "Orion", "Zenith"]
CATEGORIES = ["Notebooks", "Televisores", "Smartphones"]
RETAILERS = ["Mercado Central", "TecnoShop", "Digital House"]
PRODUCTS = ["Notebook Atlas 14", "Notebook Pro 15", "TV Vision 50", "TV Cinema 65", "Phone Air", "Phone Max"]
MODELS = ["N14", "P15", "V50", "C65", "AIR", "MAX"]

def normalize(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in plain if not unicodedata.combining(c)).split())

class DeterministicIntentEngine:
    catalog = {
        "general_summary": "Resumen general", "price_ranking": "Ranking de precios",
        "average_price": "Precio promedio", "price_evolution": "Evolución temporal",
        "retailer_comparison": "Comparación por retailer", "brand_comparison": "Comparación por marca",
        "category_comparison": "Comparación por categoría", "pipeline_status": "Estado de pipelines",
        "price_change": "Cambio absoluto y porcentual", "price_volatility": "Volatilidad de precios",
        "data_quality": "Calidad de datos", "product_search": "Búsqueda de productos",
        "product_count": "Conteos del catálogo", "cheapest_retailer": "Retailer más barato comparable",
        "price_dispersion": "Dispersión y mediana", "pipeline_failures": "Fallos de pipelines",
    }

    def _filters(self, question: str) -> QueryFilters:
        q = normalize(question)
        find = lambda values: next((x for x in values if normalize(x) in q), None)
        below = re.search(
            r"(?:debajo de|menos de)\s*(?:usd|\$)?\s*([\d.,]+)"
            r"|(?:precio\s+hasta|hasta\s+(?:usd|\$))\s*([\d.,]+)", q
        )
        above = re.search(
            r"(?:encima de|mas de)\s*(?:usd|\$)?\s*([\d.,]+)"
            r"|(?:precio\s+desde|desde\s+(?:usd|\$))\s*([\d.,]+)", q
        )
        count = re.search(r"(?:top|primeros?|mostrar?|mostrame)\s+(\d+)", q)
        run_id = re.search(r"\b(DEMO-RUN-\d{3})\b", question, re.I)
        def parse(match):
            if not match:
                return None
            raw = next(group for group in match.groups() if group is not None)
            return float(raw.replace(".", "").replace(",", "."))
        return QueryFilters(brand=find(BRANDS), category=find(CATEGORIES), retailer=find(RETAILERS),
            product=find(PRODUCTS), model=find(MODELS), run_id=run_id.group(1).upper() if run_id else None,
            max_price=parse(below), min_price=parse(above), limit=min(int(count.group(1)), 1000) if count else 10)

    def classify(self, question: str) -> str:
        q = normalize(question)
        if ("fall" in q or "error" in q or "parcial" in q) and ("pipeline" in q or "ejecucion" in q): return "pipeline_failures"
        if "calidad" in q or "problemas de datos" in q: return "data_quality"
        if "volatil" in q or "desviacion" in q: return "price_volatility"
        if "dispersion" in q or "mediana" in q or "rango de precios" in q: return "price_dispersion"
        if "retailer mas barato" in q or "tienda mas barata" in q or "comercio mas barato" in q: return "cheapest_retailer"
        if "variacion" in q or "cambio de precio" in q or "aument" in q or "bajaron" in q: return "price_change"
        if "cuantos productos" in q or "cantidad de productos" in q or "cantidad de modelos" in q: return "product_count"
        if q.startswith("buscar ") or "busqueda" in q or "encontrar productos" in q: return "product_search"
        if "pipeline" in q or "ejecucion" in q or "proceso" in q: return "pipeline_status"
        if "evolucion" in q or "histor" in q or "tiempo" in q: return "price_evolution"
        if "retailer" in q or "comercio" in q or "tienda" in q or "cadena" in q: return "retailer_comparison"
        if "por marca" in q or "entre marcas" in q or "fabricante" in q: return "brand_comparison"
        if "por categoria" in q or "categorias" in q: return "category_comparison"
        if any(x in q for x in ("barato", "menor precio", "caro", "mayor precio")): return "price_ranking"
        if "precio promedio" in q or "promedio de precio" in q: return "average_price"
        return "general_summary"

    def plan(self, question: str, forced_intent: str | None = None, filters: QueryFilters | None = None) -> QueryPlan:
        intent, filters = forced_intent or self.classify(question), filters or self._filters(question)
        if intent not in self.catalog: raise ValueError(f"Intención no autorizada: {intent}")
        dr = extract_date_range(question); q = normalize(question)
        is_pipeline = intent in ("pipeline_status", "pipeline_failures")
        is_quality = intent == "data_quality"
        date_column = "started_at" if is_pipeline else "executed_at" if is_quality else "observed_at"
        params, clauses = {}, []
        if not (is_pipeline or is_quality):
            params["currency"] = filters.currency; clauses.append("currency = :currency")
            for field in ("brand", "category", "retailer", "product", "model"):
                if value := getattr(filters, field): clauses.append(f"{field} = :{field}"); params[field] = value
            if filters.min_price is not None: clauses.append("price >= :min_price"); params["min_price"] = filters.min_price
            if filters.max_price is not None: clauses.append("price <= :max_price"); params["max_price"] = filters.max_price
        if is_quality and filters.run_id: clauses.append("run_id = :run_id"); params["run_id"] = filters.run_id
        if dr.start: clauses.append(f"date({date_column}) >= :date_start"); params["date_start"] = dr.start.isoformat()
        if dr.end: clauses.append(f"date({date_column}) <= :date_end"); params["date_end"] = dr.end.isoformat()
        where = " AND ".join(clauses) or "1 = 1"
        sql, tables, metrics, dims, chart, minimum, identity = self._template(intent, where, filters.limit, q)
        ordering = {
            "price_ranking": [f"price {'desc' if 'caro' in q or 'mayor precio' in q else 'asc'}"],
            "product_search": [f"price {'desc' if 'caro' in q or 'mayor precio' in q else 'asc'}"],
            "price_evolution": ["period asc"],
            "retailer_comparison": ["average_price asc"],
            "brand_comparison": ["average_price asc"],
            "category_comparison": ["average_price asc"],
            "price_change": ["percentage_change desc"],
            "price_volatility": ["coefficient_variation desc"],
            "data_quality": ["affected_records desc"],
            "product_count": ["products desc"],
            "cheapest_retailer": ["average_price asc"],
            "price_dispersion": ["price_range desc"],
            "pipeline_failures": ["started_at desc"],
            "pipeline_status": ["status asc"],
        }.get(intent, [])
        return QueryPlan(intent=intent, normalized_question=q, required_tables=tables, filters=filters,
            metrics=metrics, dimensions=dims, grouping=dims, ordering=ordering, date_range=dr, proposed_sql=sql,
            parameters=params, result_limit=max(filters.limit, 1000), chart_type=chart,
            comparison_identity=identity, minimum_observations=minimum)

    def _template(self, intent, where, limit, q):
        if intent == "general_summary":
            return ("SELECT COUNT(*) AS observations, COUNT(DISTINCT product) AS products, COUNT(DISTINCT brand) AS brands, "
                "COUNT(DISTINCT retailer) AS retailers, ROUND(AVG(price),2) AS average_price FROM price_observations WHERE " + where,
                ["price_observations"], ["observations", "products", "average_price"], [], "kpi", 1, None)
        if intent in ("price_ranking", "product_search"):
            direction = "DESC" if "caro" in q or "mayor precio" in q else "ASC"
            return (f"SELECT product, brand, category, model, retailer, price, currency, observed_at FROM price_observations WHERE {where} ORDER BY price {direction} LIMIT {limit}",
                ["price_observations"], ["minimum_price"], ["product", "retailer"], "horizontal_bar" if intent == "price_ranking" else "table", 1, None)
        if intent == "average_price":
            return (f"SELECT ROUND(AVG(price),2) AS average_price, currency, COUNT(*) AS observations FROM price_observations WHERE {where} GROUP BY currency",
                ["price_observations"], ["average_price", "observations"], ["currency"], "kpi", 1, None)
        if intent == "price_evolution":
            return (f"SELECT SUBSTR(observed_at,1,7) AS period, ROUND(AVG(price),2) AS average_price, currency, COUNT(*) AS observations FROM price_observations WHERE {where} GROUP BY period, currency ORDER BY period",
                ["price_observations"], ["average_price", "observations"], ["period"], "line", 1, None)
        group = {"retailer_comparison":"retailer", "brand_comparison":"brand", "category_comparison":"category"}.get(intent)
        if group:
            return (f"SELECT {group}, ROUND(AVG(price),2) AS average_price, COUNT(*) AS observations, currency FROM price_observations WHERE {where} GROUP BY {group}, currency ORDER BY average_price",
                ["price_observations"], ["average_price", "observations"], [group], "bar", 1, None)
        if intent == "price_change":
            sql = f"""WITH ranked AS (SELECT product, model, retailer, currency, price, observed_at,
            ROW_NUMBER() OVER (PARTITION BY model, retailer, currency ORDER BY observed_at, id) AS first_rank,
            ROW_NUMBER() OVER (PARTITION BY model, retailer, currency ORDER BY observed_at DESC, id DESC) AS last_rank,
            COUNT(*) OVER (PARTITION BY model, retailer, currency) AS observations FROM price_observations WHERE {where}),
            changes AS (SELECT product, model, retailer, currency, MAX(CASE WHEN first_rank=1 THEN price END) AS first_price,
            MAX(CASE WHEN last_rank=1 THEN price END) AS last_price, MAX(observations) AS observations
            FROM ranked GROUP BY product, model, retailer, currency)
            SELECT product, model, retailer, currency, first_price, last_price, ROUND(last_price-first_price,2) AS absolute_change,
            ROUND(100.0*(last_price-first_price)/NULLIF(first_price,0),2) AS percentage_change, observations
            FROM changes WHERE observations >= 2 ORDER BY ABS(percentage_change) DESC LIMIT {limit}"""
            return sql, ["price_observations"], ["absolute_change", "percentage_change", "observations"], ["product", "model", "retailer"], "bar", 2, "model"
        if intent == "price_volatility":
            sql = f"""SELECT product, model, retailer, currency, COUNT(*) AS observations, ROUND(AVG(price),2) AS average_price,
            ROUND(SQRT(MAX(AVG(price*price)-AVG(price)*AVG(price),0)),2) AS standard_deviation,
            ROUND(MAX(price)-MIN(price),2) AS price_range,
            ROUND(100.0*SQRT(MAX(AVG(price*price)-AVG(price)*AVG(price),0))/NULLIF(AVG(price),0),2) AS coefficient_variation
            FROM price_observations WHERE {where} GROUP BY product, model, retailer, currency HAVING COUNT(*) >= 3
            ORDER BY coefficient_variation DESC LIMIT {limit}"""
            return sql, ["price_observations"], ["standard_deviation", "price_range", "coefficient_variation", "observations"], ["product", "model", "retailer"], "scatter", 3, "model"
        if intent == "data_quality":
            sql = f"""SELECT severity, result, COUNT(*) AS checks, SUM(affected_records) AS affected_records,
            ROUND(100.0*SUM(CASE WHEN result != 'passed' THEN 1 ELSE 0 END)/COUNT(*),2) AS quality_issue_rate
            FROM data_quality_results WHERE {where} GROUP BY severity, result ORDER BY affected_records DESC"""
            return sql, ["data_quality_results"], ["quality_issue_rate"], ["severity", "result"], "bar", 1, None
        if intent == "product_count":
            group = "brand" if "marca" in q else "retailer" if "retailer" in q or "tienda" in q else "category" if "categoria" in q else "currency"
            sql = f"SELECT {group}, COUNT(DISTINCT product) AS products, COUNT(DISTINCT model) AS models, COUNT(*) AS observations FROM price_observations WHERE {where} GROUP BY {group} ORDER BY products DESC"
            return sql, ["price_observations"], ["products", "models", "observations"], [group], "bar", 1, None
        if intent == "cheapest_retailer":
            sql = f"""WITH comparable AS (SELECT model, product, retailer, currency, AVG(price) AS average_price
            FROM price_observations WHERE {where} GROUP BY model, product, retailer, currency),
            eligible AS (SELECT model, currency FROM comparable GROUP BY model, currency HAVING COUNT(DISTINCT retailer) >= 2),
            ranked AS (SELECT c.model, c.product, c.retailer, c.currency, c.average_price,
            ROW_NUMBER() OVER (PARTITION BY c.model ORDER BY c.average_price) AS price_rank
            FROM comparable AS c JOIN eligible AS e ON c.model=e.model AND c.currency=e.currency)
            SELECT model, product, retailer, currency, ROUND(average_price,2) AS average_price
            FROM ranked WHERE price_rank=1 ORDER BY average_price LIMIT {limit}"""
            return sql, ["price_observations"], ["average_price", "retailers"], ["model", "retailer"], "bar", 2, "model"
        if intent == "price_dispersion":
            sql = f"""WITH ordered AS (SELECT product, model, retailer, currency, price,
            ROW_NUMBER() OVER (PARTITION BY model ORDER BY price) AS rn, COUNT(*) OVER (PARTITION BY model) AS cnt
            FROM price_observations WHERE {where})
            SELECT product, model, currency, ROUND(MIN(price),2) AS minimum_price, ROUND(MAX(price),2) AS maximum_price,
            ROUND(AVG(price),2) AS average_price,
            ROUND(AVG(CASE WHEN rn IN ((cnt+1)/2,(cnt+2)/2) THEN price END),2) AS median_price,
            ROUND(MAX(price)-MIN(price),2) AS price_range, COUNT(DISTINCT retailer) AS retailers, COUNT(*) AS observations
            FROM ordered GROUP BY product, model, currency HAVING COUNT(*) >= 2 ORDER BY price_range DESC LIMIT {limit}"""
            return sql, ["price_observations"], ["minimum_price", "maximum_price", "average_price", "median_price", "price_range", "retailers"], ["product", "model"], "box", 2, "model"
        if intent == "pipeline_failures":
            sql = f"""SELECT run_id, source, status, started_at, records_received, records_inserted, records_rejected,
            error_type FROM pipeline_runs WHERE ({where}) AND status IN ('failed','partial','partial_success')
            ORDER BY started_at DESC LIMIT {limit}"""
            return sql, ["pipeline_runs"], ["rejection_rate"], ["status", "error_type"], "bar", 1, None
        return ("SELECT status, COUNT(*) AS runs, SUM(records_inserted) AS records_inserted, SUM(records_rejected) AS records_rejected, "
            "ROUND(100.0*SUM(CASE WHEN status='success' THEN 1 ELSE 0 END)/COUNT(*),2) AS pipeline_success_rate "
            "FROM pipeline_runs WHERE " + where + " GROUP BY status ORDER BY status",
            ["pipeline_runs"], ["pipeline_success_rate", "rejection_rate"], ["status"], "bar", 1, None)
