import hashlib, json, re, uuid
from datetime import datetime, timezone
from sqlalchemy import create_engine, inspect, text

DDL = """CREATE TABLE IF NOT EXISTS assistant_queries (
id INTEGER PRIMARY KEY, query_id TEXT UNIQUE NOT NULL, created_at TEXT NOT NULL,
original_question TEXT NOT NULL, normalized_question TEXT NOT NULL, intent TEXT NOT NULL,
provider TEXT NOT NULL, status TEXT NOT NULL, sql_hash TEXT, rows_returned INTEGER,
execution_ms REAL, chart_type TEXT, error_type TEXT, error_message TEXT,
requested_provider TEXT, used_provider TEXT, fallback_used INTEGER DEFAULT 0, confidence REAL,
warning_count INTEGER DEFAULT 0, metric_names TEXT, dimension_names TEXT, date_from TEXT, date_to TEXT,
is_favorite INTEGER DEFAULT 0, repeated_from_query_id TEXT, result_summary TEXT,
insight_count INTEGER DEFAULT 0, last_repeated_at TEXT, filters_json TEXT)"""

MIGRATION_COLUMNS = {
    "requested_provider":"TEXT", "used_provider":"TEXT", "fallback_used":"INTEGER DEFAULT 0",
    "confidence":"REAL", "warning_count":"INTEGER DEFAULT 0", "metric_names":"TEXT",
    "dimension_names":"TEXT", "date_from":"TEXT", "date_to":"TEXT",
    "is_favorite":"INTEGER DEFAULT 0", "repeated_from_query_id":"TEXT",
    "result_summary":"TEXT", "insight_count":"INTEGER DEFAULT 0",
    "last_repeated_at":"TEXT", "filters_json":"TEXT",
}

def safe_message(message: str) -> str:
    value = re.sub(r"(?i)(api[_-]?key|password|token|secret)\s*[=:]\s*\S+", r"\1=***", str(message))
    value = re.sub(r"([a-z][a-z0-9+.-]*://)[^/@\s]+:[^/@\s]+@", r"\1***@", value, flags=re.I)
    value = re.sub(r"(?i)\b[A-Z]:\\[^\r\n,;]*", "[ruta-redactada]", value)
    value = re.sub(r"(?i)/(?:Users|home)/[^/\s]+/[^\r\n,;]*", "[ruta-redactada]", value)
    return value[:500]

class HistoryRepository:
    def __init__(self, database_url: str, enabled=True):
        self.enabled, self.engine = enabled, create_engine(database_url)
        if enabled:
            with self.engine.begin() as conn: conn.execute(text(DDL))
            self._migrate()

    def _migrate(self):
        existing = {c["name"] for c in inspect(self.engine).get_columns("assistant_queries")}
        with self.engine.begin() as conn:
            for name, sql_type in MIGRATION_COLUMNS.items():
                if name not in existing: conn.execute(text(f"ALTER TABLE assistant_queries ADD COLUMN {name} {sql_type}"))

    def record(self, response, status, repeated_from_query_id=None):
        if not self.enabled: return None
        sql_hash = hashlib.sha256(response.plan.proposed_sql.encode()).hexdigest()
        return self._insert(response.question, response.plan, status, sql_hash, response.result.row_count,
            response.result.execution_ms, len(response.warnings), None, None,
            result_summary=response.summary,
            insight_count=len(response.executive_summary.key_findings) if response.executive_summary else 0,
            repeated_from_query_id=repeated_from_query_id)

    def record_error(self, question, plan, error):
        if self.enabled:
            self._insert(question, plan, "error", None, 0, 0, len(plan.warnings),
                         type(error).__name__, safe_message(error))

    def _insert(self, question, plan, status, sql_hash, rows, ms, warning_count, error_type,
                error_message, result_summary=None, insight_count=0, repeated_from_query_id=None):
        now = datetime.now(timezone.utc).isoformat()
        values = {"qid":str(uuid.uuid4()), "created":now, "question":safe_message(question),
            "normalized":safe_message(plan.normalized_question), "intent":plan.intent, "provider":plan.provider, "status":status,
            "hash":sql_hash, "rows":rows, "ms":ms, "chart":plan.chart_type, "error_type":error_type,
            "error_message":error_message, "requested":plan.requested_provider, "used":plan.provider,
            "fallback":int(plan.fallback_used), "confidence":plan.confidence, "warnings":warning_count,
            "metrics":json.dumps(plan.metrics), "dimensions":json.dumps(plan.dimensions),
            "date_from":plan.date_range.start.isoformat() if plan.date_range.start else None,
            "date_to":plan.date_range.end.isoformat() if plan.date_range.end else None,
            "repeated_from":repeated_from_query_id, "summary":safe_message(result_summary or ""),
            "insights":insight_count, "filters":safe_message(json.dumps(
                plan.filters.model_dump(mode="json"), ensure_ascii=False
            ))}
        with self.engine.begin() as conn:
            conn.execute(text("""INSERT INTO assistant_queries
            (query_id,created_at,original_question,normalized_question,intent,provider,status,sql_hash,rows_returned,
            execution_ms,chart_type,error_type,error_message,requested_provider,used_provider,fallback_used,confidence,
            warning_count,metric_names,dimension_names,date_from,date_to,repeated_from_query_id,result_summary,
            insight_count,filters_json) VALUES
            (:qid,:created,:question,:normalized,:intent,:provider,:status,:hash,:rows,:ms,:chart,:error_type,:error_message,
            :requested,:used,:fallback,:confidence,:warnings,:metrics,:dimensions,:date_from,:date_to,:repeated_from,
            :summary,:insights,:filters)"""), values)
            if repeated_from_query_id:
                conn.execute(text("""UPDATE assistant_queries SET last_repeated_at=:repeated
                WHERE query_id=:source"""), {"repeated":now, "source":repeated_from_query_id})
        return values["qid"]

    def list_recent(self, limit=100, intent=None, provider=None, status=None, search=None,
                    favorites_only=False, order="desc"):
        if not self.enabled: return []
        clauses, params = [], {"limit":min(max(int(limit), 1), 500)}
        if intent:
            clauses.append("intent=:intent"); params["intent"] = intent
        if provider:
            clauses.append("used_provider=:provider"); params["provider"] = provider
        if status:
            clauses.append("status=:status"); params["status"] = status
        if search:
            clauses.append("original_question LIKE :search"); params["search"] = f"%{safe_message(search)}%"
        if favorites_only:
            clauses.append("is_favorite=1")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        direction = "ASC" if str(order).lower() == "asc" else "DESC"
        with self.engine.connect() as conn:
            return [dict(r._mapping) for r in conn.execute(text(f"""SELECT query_id, created_at,
            original_question, intent, status, rows_returned, execution_ms, requested_provider,
            used_provider, fallback_used, confidence, warning_count, is_favorite,
            repeated_from_query_id, result_summary, insight_count, last_repeated_at,
            filters_json, date_from, date_to
            FROM assistant_queries{where} ORDER BY id {direction} LIMIT :limit"""), params)]

    def get_query(self, query_id):
        if not self.enabled: return None
        with self.engine.connect() as conn:
            row = conn.execute(text("""SELECT query_id, original_question, intent, used_provider,
            is_favorite, filters_json, date_from, date_to FROM assistant_queries
            WHERE query_id=:query_id"""), {"query_id":query_id}).mappings().first()
        return dict(row) if row else None

    def set_favorite(self, query_id, favorite=True):
        if not self.enabled: return False
        with self.engine.begin() as conn:
            result = conn.execute(text("""UPDATE assistant_queries SET is_favorite=:favorite
            WHERE query_id=:query_id"""), {"favorite":int(bool(favorite)), "query_id":query_id})
        return result.rowcount == 1

    def usage_dashboard(self):
        empty = {"total_queries":0, "successful_queries":0, "fallback_queries":0,
                 "average_duration_ms":0.0, "favorite_queries":0,
                 "top_intents":[], "queries_by_day":[], "providers":[], "errors":[],
                 "status_counts":[]}
        if not self.enabled: return empty
        with self.engine.connect() as conn:
            totals = conn.execute(text("""SELECT COUNT(*) AS total_queries,
                SUM(CASE WHEN status='success' THEN 1 ELSE 0 END) AS successful_queries,
                SUM(CASE WHEN fallback_used=1 THEN 1 ELSE 0 END) AS fallback_queries,
                AVG(execution_ms) AS average_duration_ms,
                SUM(CASE WHEN is_favorite=1 THEN 1 ELSE 0 END) AS favorite_queries
                FROM assistant_queries""")).mappings().one()
            def rows(sql):
                return [dict(row) for row in conn.execute(text(sql)).mappings()]
            dashboard = dict(totals)
            dashboard["top_intents"] = rows("""SELECT intent, COUNT(*) AS queries FROM assistant_queries
                GROUP BY intent ORDER BY queries DESC, intent LIMIT 10""")
            dashboard["queries_by_day"] = rows("""SELECT SUBSTR(created_at,1,10) AS day, COUNT(*) AS queries
                FROM assistant_queries GROUP BY day ORDER BY day""")
            dashboard["providers"] = rows("""SELECT COALESCE(used_provider,provider) AS provider,
                COUNT(*) AS queries FROM assistant_queries GROUP BY COALESCE(used_provider,provider)
                ORDER BY queries DESC""")
            dashboard["errors"] = rows("""SELECT error_type, COUNT(*) AS errors FROM assistant_queries
                WHERE status='error' GROUP BY error_type ORDER BY errors DESC""")
            dashboard["status_counts"] = rows("""SELECT status, COUNT(*) AS queries
                FROM assistant_queries GROUP BY status ORDER BY status""")
        for key in ("total_queries", "successful_queries", "fallback_queries", "favorite_queries"):
            dashboard[key] = int(dashboard.get(key) or 0)
        dashboard["average_duration_ms"] = round(float(dashboard.get("average_duration_ms") or 0), 2)
        return dashboard

    def close(self):
        self.engine.dispose()
