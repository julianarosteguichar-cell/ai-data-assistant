from __future__ import annotations
import re
from dataclasses import dataclass
import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError
from ai_data_assistant.schema import SCHEMA_CONTRACT

class SQLSecurityError(ValueError):
    """Consulta rechazada antes de llegar a la base."""

@dataclass(frozen=True)
class ValidatedSQL:
    sql: str
    tables: frozenset[str]

class SQLValidator:
    ALLOWED_FUNCTIONS = frozenset({"ABS", "AND", "AVG", "CASE", "COUNT", "DATE", "GREATEST", "IF", "IN", "MAX", "MIN",
        "NULLIF", "OR", "ROUND", "ROW_NUMBER", "SQRT", "SUBSTR", "SUBSTRING", "SUM"})
    SYSTEM_TABLE_PREFIXES = ("sqlite_", "pg_", "information_schema", "mysql.", "sys.")
    ALLOWED_MULTI_TABLE_SETS = frozenset({
        frozenset({"pipeline_runs", "data_quality_results"}),
    })

    def __init__(self, allowed_tables=None, allowed_columns=None, max_rows: int = 1000, dialect: str = "sqlite"):
        contract = {k.lower(): {c.lower() for c in v["columns"]} for k, v in SCHEMA_CONTRACT.items()}
        self.allowed_tables = frozenset(t.lower() for t in (allowed_tables or contract))
        union_columns = set().union(*(contract.get(t, set()) for t in self.allowed_tables))
        self.allowed_columns = frozenset(c.lower() for c in (allowed_columns or union_columns))
        self.columns_by_table = {t: contract.get(t, set()) for t in self.allowed_tables}
        self.max_rows, self.dialect = max_rows, dialect

    def validate(self, sql: str) -> ValidatedSQL:
        if not isinstance(sql, str) or not sql.strip(): raise SQLSecurityError("La consulta está vacía")
        if any(token in sql for token in ("--", "/*", "*/", "#")): raise SQLSecurityError("No se permiten comentarios SQL")
        try: statements = sqlglot.parse(sql, read=self.dialect)
        except ParseError as exc: raise SQLSecurityError("SQL inválido") from exc
        if len(statements) != 1: raise SQLSecurityError("No se permiten múltiples sentencias")
        root = statements[0]
        if not isinstance(root, exp.Select): raise SQLSecurityError("Solo se permiten SELECT o WITH seguido de SELECT")
        forbidden_types = tuple(getattr(exp, name) for name in ("Insert", "Update", "Delete", "Create", "Drop", "Alter",
            "Merge", "Command", "Transaction", "Copy", "Into", "Lock", "Use", "Grant", "Revoke", "Set",
            "Execute") if hasattr(exp, name))
        if any(isinstance(node, forbidden_types) for node in root.walk()):
            raise SQLSecurityError("La consulta contiene una operación estructural no permitida")
        with_clause = root.args.get("with_")
        if with_clause and with_clause.args.get("recursive"):
            raise SQLSecurityError("No se permiten CTE recursivas")

        ctes = {cte.alias_or_name.lower() for cte in root.find_all(exp.CTE)}
        derived_sources = {}
        for cte in root.find_all(exp.CTE):
            projected = {name.lower() for name in cte.this.named_selects if name and name != "*"}
            declared = {name.lower() for name in cte.alias_column_names}
            derived_sources[cte.alias_or_name.lower()] = declared or projected
        for subquery in root.find_all(exp.Subquery):
            if subquery.alias_or_name:
                derived_sources[subquery.alias_or_name.lower()] = {
                    name.lower() for name in subquery.this.named_selects if name and name != "*"
                }

        tables, alias_map = set(), {}
        for table in root.find_all(exp.Table):
            name = table.name.lower()
            if table.db or table.catalog: raise SQLSecurityError("No se permiten nombres de esquema o catálogo")
            if name.startswith(self.SYSTEM_TABLE_PREFIXES): raise SQLSecurityError("No se permiten tablas del sistema")
            alias_map[table.alias_or_name.lower()] = name
            if name not in ctes:
                if name not in self.allowed_tables: raise SQLSecurityError(f"Tabla no autorizada: {name}")
                tables.add(name)
        if not tables: raise SQLSecurityError("La consulta debe acceder a una tabla autorizada")
        if len(tables) > 1 and frozenset(tables) not in self.ALLOWED_MULTI_TABLE_SETS:
            raise SQLSecurityError("Relación entre tablas no autorizada")

        for join in root.find_all(exp.Join):
            kind = (join.args.get("kind") or "").upper()
            method = (join.args.get("method") or "").upper()
            if kind == "CROSS" or method == "NATURAL":
                raise SQLSecurityError("No se permiten CROSS JOIN ni NATURAL JOIN")
            if not join.args.get("on") and not join.args.get("using"):
                raise SQLSecurityError("Los JOIN deben declarar ON o USING")
        if tables == {"pipeline_runs", "data_quality_results"}:
            join_columns = {column.name.lower() for join in root.find_all(exp.Join)
                            for column in join.find_all(exp.Column)}
            using_columns = {identifier.name.lower() for join in root.find_all(exp.Join)
                             for identifier in (join.args.get("using") or [])}
            if "run_id" not in join_columns | using_columns:
                raise SQLSecurityError("La relación autorizada debe utilizar run_id")

        def nearest_select(node):
            parent = node.parent
            while parent is not None and not isinstance(parent, exp.Select):
                parent = parent.parent
            return parent

        def source_columns(select):
            available = set()
            relations = []
            from_clause = select.args.get("from_")
            if from_clause and from_clause.this is not None:
                relations.append(from_clause.this)
            relations.extend(join.this for join in select.args.get("joins") or [])
            for relation in relations:
                if isinstance(relation, exp.Table):
                    source_name = relation.name.lower()
                    if source_name in derived_sources:
                        available.update(derived_sources[source_name])
                    else:
                        physical_name = alias_map.get(relation.alias_or_name.lower(), source_name)
                        available.update(self.columns_by_table.get(physical_name, set()))
                elif isinstance(relation, exp.Subquery) and relation.alias_or_name:
                    available.update(derived_sources.get(relation.alias_or_name.lower(), set()))
            return available

        for column in root.find_all(exp.Column):
            name, qualifier = column.name.lower(), column.table.lower()
            if qualifier:
                source = alias_map.get(qualifier, qualifier)
                if source in self.allowed_tables and name != "*" and name not in self.columns_by_table[source]:
                    raise SQLSecurityError(f"Columna no autorizada: {qualifier}.{name}")
                if source in derived_sources and name != "*" and name not in derived_sources[source]:
                    raise SQLSecurityError(f"Columna no proyectada por {qualifier}: {name}")
                if source not in self.allowed_tables and source not in derived_sources:
                    raise SQLSecurityError(f"Alias no autorizado: {qualifier}")
            elif name == "*":
                continue
            else:
                select = nearest_select(column)
                available = source_columns(select) if select is not None else set()
                projection_aliases = {
                    expression.alias_or_name.lower()
                    for expression in (select.args.get("expressions") or [])
                    if expression.alias_or_name
                } if select is not None else set()
                parent = column.parent
                alias_context = False
                while parent is not None and parent is not select:
                    if isinstance(parent, (exp.Order, exp.Group, exp.Having, exp.Qualify)):
                        alias_context = True
                    parent = parent.parent
                if name not in available and not (alias_context and name in projection_aliases):
                    raise SQLSecurityError(f"Columna no autorizada en el origen consultado: {name}")

        for function in root.find_all(exp.Func):
            name = function.sql_name().upper()
            if name == "ANONYMOUS": name = str(function.this).upper()
            if name not in self.ALLOWED_FUNCTIONS:
                raise SQLSecurityError(f"Función no autorizada: {name}")

        limits = list(root.find_all(exp.Limit))
        for nested_limit in limits:
            expression = nested_limit.expression
            if not isinstance(expression, exp.Literal) or not expression.is_int:
                raise SQLSecurityError("LIMIT debe ser un entero literal")
            if int(expression.this) < 0:
                raise SQLSecurityError("LIMIT no puede ser negativo")
        limit = root.args.get("limit")
        if limit:
            expression = limit.expression
            if int(expression.this) > self.max_rows: root = root.limit(self.max_rows)
        else: root = root.limit(self.max_rows)
        return ValidatedSQL(sql=root.sql(dialect=self.dialect), tables=frozenset(tables))
