from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from ai_data_assistant.analysis import AnalysisService, HOME_SUGGESTIONS
from ai_data_assistant.config import PROJECT_ROOT, get_settings
from ai_data_assistant.database import ReadOnlyDatabase
from ai_data_assistant.database.demo import create_demo_database
from ai_data_assistant.export import to_csv, to_excel
from ai_data_assistant.history import HistoryRepository
from ai_data_assistant.intents.engine import (
    BRANDS, CATEGORIES, MODELS, PRODUCTS, RETAILERS, DeterministicIntentEngine,
)
from ai_data_assistant.logging_config import configure_logging
from ai_data_assistant.models import QueryFilters
from ai_data_assistant.providers import (
    DeterministicProvider, OllamaProvider, OpenAICompatibleProvider, ProviderUnavailableError,
)
from ai_data_assistant.schema import METRIC_CATALOG
from ai_data_assistant.schema.contract import SCHEMA_CONTRACT, SYNONYMS
from ai_data_assistant.ui import format_result_frame, validate_explorer_selection
from ai_data_assistant.visualization import build_chart


st.set_page_config(page_title="AI Data Assistant", page_icon="📊", layout="wide")


@st.cache_resource
def resources():
    settings = get_settings()
    configure_logging(settings.log_level, PROJECT_ROOT / settings.log_dir)
    demo = PROJECT_ROOT / "database" / "assistant_demo.db"
    if settings.database_url == "sqlite:///database/assistant_demo.db" and not demo.exists():
        create_demo_database(demo)
    if settings.assistant_mode == "ollama":
        provider = OllamaProvider(
            settings.ollama_base_url, settings.ollama_model, settings.ollama_timeout_seconds
        )
    elif settings.assistant_mode == "openai_compatible":
        provider = OpenAICompatibleProvider()
    else:
        provider = DeterministicProvider()
    database = ReadOnlyDatabase(
        settings.resolved_database_url(), settings.max_query_rows, settings.query_timeout_seconds
    )
    history = HistoryRepository(
        settings.resolved_database_url(history=True), settings.enable_query_history
    )
    return settings, database, history, AnalysisService(provider, database, history)


settings, db, history, service = resources()
intent_engine = DeterministicIntentEngine()


def run_analysis(question, *, plan=None, repeated_from=None, state_key="last_response"):
    try:
        with st.spinner("Analizando datos y preparando insights…"):
            st.session_state[state_key] = service.analyze(
                question.strip(), plan=plan, repeated_from_query_id=repeated_from
            )
        return True
    except ProviderUnavailableError as exc:
        st.error(str(exc))
        st.info("Use el modo determinístico para continuar sin un proveedor externo.")
    except Exception as exc:
        st.error(f"No fue posible completar el análisis: {exc}")
    return False


def repeat_analysis(query_id, state_key="last_response"):
    try:
        with st.spinner("Repitiendo el análisis con datos actuales…"):
            st.session_state[state_key] = service.repeat(query_id)
        return True
    except Exception as exc:
        st.error(f"No fue posible repetir el análisis: {exc}")
        return False


def render_response(response, key_prefix="analysis"):
    executive = response.executive_summary
    st.subheader(executive.headline if executive else response.summary)
    st.caption(
        f"{response.plan.date_range.label.title()} · {response.result.row_count} filas · "
        f"{response.result.execution_ms:.2f} ms"
    )

    if response.kpis:
        columns = st.columns(min(len(response.kpis), 5))
        for column, (label, value) in zip(columns, response.kpis.items()):
            column.metric(label.replace("_", " ").title(), value)

    if executive:
        st.markdown("#### Hallazgos clave")
        for finding in executive.key_findings[:5]:
            message = f"**{finding.title}.** {finding.statement}"
            if finding.severity == "critical":
                st.error(message)
            elif finding.severity == "warning":
                st.warning(message)
            elif finding.severity == "positive":
                st.success(message)
            else:
                st.info(message)
        for warning in executive.warnings:
            st.warning(warning)
        for limitation in executive.limitations:
            st.caption(f"Limitación: {limitation}")

    if response.result.rows:
        st.dataframe(format_result_frame(response.result.rows), width="stretch", hide_index=True)
        chart = build_chart(response.plan, response.result.rows)
        if chart is not None:
            st.plotly_chart(chart, width="stretch")
    else:
        st.info("No hay resultados para los filtros seleccionados. Pruebe ampliar el período o quitar filtros.")

    if executive and executive.recommended_followups:
        st.markdown("#### Análisis relacionados")
        related_columns = st.columns(len(executive.recommended_followups))
        for index, (column, suggestion) in enumerate(zip(related_columns, executive.recommended_followups)):
            if column.button(
                suggestion.label,
                key=f"{key_prefix}_related_{index}_{response.history_query_id or 'current'}",
                width="stretch",
            ):
                target_state = {
                    "assistant": "last_response",
                    "guided": "guided_response",
                    "history": "history_response",
                }.get(key_prefix, "last_response")
                run_analysis(suggestion.question, state_key=target_state)

    action_columns = st.columns([1, 1, 3])
    if response.history_query_id and action_columns[0].button(
        "⭐ Guardar favorito", key=f"{key_prefix}_favorite_{response.history_query_id}"
    ):
        history.set_favorite(response.history_query_id, True)
        st.success("Análisis agregado a favoritos.")
    if action_columns[1].button("Repetir", key=f"{key_prefix}_repeat"):
        target_state = {
            "assistant": "last_response",
            "guided": "guided_response",
            "history": "history_response",
        }.get(key_prefix, "last_response")
        if response.history_query_id:
            repeat_analysis(response.history_query_id, state_key=target_state)
        else:
            run_analysis(response.question, state_key=target_state)

    with st.expander("Detalles técnicos"):
        st.json({
            "query_plan": response.plan.model_dump(mode="json", exclude={"proposed_sql"}),
            "provider_requested": response.plan.requested_provider,
            "provider_used": response.plan.provider,
            "fallback": response.plan.fallback_used,
            "fallback_reason": response.plan.fallback_reason,
            "execution_ms": response.result.execution_ms,
            "warnings": response.warnings,
        })
        if settings.show_generated_sql:
            st.code(response.plan.proposed_sql, language="sql")

    export_columns = st.columns(2)
    export_columns[0].download_button(
        "Descargar resultados CSV", to_csv(response), "resultados.csv", "text/csv",
        key=f"{key_prefix}_csv",
    )
    export_columns[1].download_button(
        "Descargar análisis Excel", to_excel(response), "analisis_ejecutivo.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"{key_prefix}_excel",
    )


st.title("AI Data Assistant")
st.caption("Análisis de negocio trazable, respaldado por SQL validado y datos.")
assistant_tab, explorer_tab, history_tab, usage_tab, dictionary_tab, diagnostic_tab = st.tabs(
    ["Asistente", "Explorador guiado", "Historial y favoritos", "Uso", "Diccionario", "Diagnóstico"]
)


with assistant_tab:
    st.markdown("### ¿Qué quiere analizar?")
    category_columns = st.columns(3)
    pending_question = None
    for category_index, (category, suggestions) in enumerate(HOME_SUGGESTIONS.items()):
        with category_columns[category_index % 3]:
            st.markdown(f"**{category}**")
            for suggestion_index, suggestion in enumerate(suggestions):
                if st.button(
                    suggestion.label,
                    key=f"home_{category}_{suggestion_index}",
                    width="stretch",
                ):
                    pending_question = suggestion.question

    if pending_question:
        st.session_state["question_input"] = pending_question
        run_analysis(pending_question)

    question = st.text_input(
        "Pregunta de negocio",
        key="question_input",
        placeholder="Ej.: ¿Qué retailer es más barato para productos comparables?",
    )
    if st.button("Analizar", type="primary", disabled=not question.strip(), width="stretch"):
        run_analysis(question)
    if "last_response" in st.session_state:
        render_response(st.session_state["last_response"], "assistant")


with explorer_tab:
    st.markdown("### Construya un análisis validado")
    first_row = st.columns(3)
    intent = first_row[0].selectbox(
        "Intención", list(intent_engine.catalog), format_func=lambda value: intent_engine.catalog[value]
    )
    brand = first_row[1].selectbox("Marca", ["Todas"] + BRANDS)
    category = first_row[2].selectbox("Categoría", ["Todas"] + CATEGORIES)

    second_row = st.columns(4)
    retailer = second_row[0].selectbox("Retailer", ["Todos"] + RETAILERS)
    product = second_row[1].selectbox("Producto", ["Todos"] + PRODUCTS)
    model = second_row[2].selectbox("Modelo", ["Todos"] + MODELS)
    currency = second_row[3].text_input("Moneda", value=settings.default_currency, max_chars=3).upper()

    third_row = st.columns(4)
    min_price = third_row[0].number_input("Precio mínimo", min_value=0.0, value=None)
    max_price = third_row[1].number_input("Precio máximo", min_value=0.0, value=None)
    limit = third_row[2].number_input("Límite", min_value=1, max_value=1000, value=10)
    use_dates = third_row[3].checkbox("Aplicar rango de fechas")
    date_range = st.date_input(
        "Período", value=(date(date.today().year, 1, 1), date.today()),
        disabled=not use_dates,
    )

    filter_error = None
    try:
        guided_filters = QueryFilters(
            brand=None if brand == "Todas" else brand,
            category=None if category == "Todas" else category,
            retailer=None if retailer == "Todos" else retailer,
            product=None if product == "Todos" else product,
            model=None if model == "Todos" else model,
            currency=currency,
            min_price=min_price,
            max_price=max_price,
            limit=int(limit),
        )
    except Exception as exc:
        guided_filters = QueryFilters(currency=settings.default_currency, limit=int(limit))
        filter_error = f"Revise los filtros seleccionados: {exc}"
    guided_question = intent_engine.catalog[intent]
    if use_dates and isinstance(date_range, tuple) and len(date_range) == 2:
        guided_question += f" desde {date_range[0].isoformat()} hasta {date_range[1].isoformat()}"
    try:
        preview_plan = intent_engine.plan(
            guided_question, forced_intent=intent, filters=guided_filters
        )
        selection_row = st.columns(3)
        metric = selection_row[0].selectbox("Métrica", preview_plan.metrics)
        dimension = selection_row[1].selectbox(
            "Dimensión", ["Sin dimensión"] + preview_plan.dimensions
        )
        ordering = selection_row[2].selectbox(
            "Ordenamiento", ["Predeterminado"] + preview_plan.ordering
        )
        errors = validate_explorer_selection(
            preview_plan, metric, None if dimension == "Sin dimensión" else dimension
        )
        if filter_error:
            errors.insert(0, filter_error)
        if ordering != "Predeterminado" and ordering not in preview_plan.ordering:
            errors.append("El ordenamiento seleccionado no pertenece al plan.")
        with st.expander("Vista previa del QueryPlan", expanded=True):
            st.json({
                "intent": preview_plan.intent,
                "metrics": preview_plan.metrics,
                "dimensions": preview_plan.dimensions,
                "filters": preview_plan.filters.model_dump(mode="json"),
                "date_range": preview_plan.date_range.model_dump(mode="json"),
                "ordering": preview_plan.ordering,
                "result_limit": preview_plan.result_limit,
                "chart_type": preview_plan.chart_type,
            })
        for error in errors:
            st.warning(error)
        if st.button(
            "Ejecutar plan validado", type="primary", disabled=bool(errors), width="stretch"
        ):
            run_analysis(guided_question, plan=preview_plan, state_key="guided_response")
    except Exception as exc:
        st.error(f"La combinación seleccionada no es válida: {exc}")

    if "guided_response" in st.session_state:
        render_response(st.session_state["guided_response"], "guided")


with history_tab:
    st.markdown("### Consultas recientes y favoritas")
    filter_columns = st.columns(5)
    history_intent = filter_columns[0].selectbox(
        "Intención", ["Todas"] + list(intent_engine.catalog), key="history_intent"
    )
    history_provider = filter_columns[1].selectbox(
        "Proveedor", ["Todos", "deterministic", "ollama"], key="history_provider"
    )
    history_status = filter_columns[2].selectbox(
        "Estado", ["Todos", "success", "error"], key="history_status"
    )
    favorites_only = filter_columns[3].checkbox("Solo favoritos")
    ascending = filter_columns[4].checkbox("Más antiguas primero")
    history_search = st.text_input("Buscar en preguntas")
    recent = history.list_recent(
        intent=None if history_intent == "Todas" else history_intent,
        provider=None if history_provider == "Todos" else history_provider,
        status=None if history_status == "Todos" else history_status,
        search=history_search or None,
        favorites_only=favorites_only,
        order="asc" if ascending else "desc",
    )
    if not recent:
        st.info("Todavía no hay consultas que coincidan con los filtros.")
    for item in recent[:50]:
        star = "⭐ " if item["is_favorite"] else ""
        label = f"{star}{item['created_at'][:16]} · {item['original_question']}"
        with st.expander(label):
            st.write(item.get("result_summary") or "Sin resumen disponible.")
            st.caption(
                f"{item['intent']} · {item['used_provider']} · {item['rows_returned']} filas · "
                f"{float(item['execution_ms'] or 0):.2f} ms · {item['warning_count']} advertencias"
            )
            action_columns = st.columns(3)
            if action_columns[0].button("Repetir", key=f"history_repeat_{item['query_id']}"):
                if repeat_analysis(item["query_id"], state_key="history_response"):
                    st.success("Consulta repetida con datos actuales.")
            favorite_label = "Quitar favorito" if item["is_favorite"] else "Marcar favorito"
            if action_columns[1].button(favorite_label, key=f"history_favorite_{item['query_id']}"):
                history.set_favorite(item["query_id"], not bool(item["is_favorite"]))
                st.rerun()
            action_columns[2].caption(
                "Fallback: sí" if item["fallback_used"] else "Fallback: no"
            )
    if "history_response" in st.session_state:
        render_response(st.session_state["history_response"], "history")


with usage_tab:
    st.markdown("### Uso del asistente")
    dashboard = history.usage_dashboard()
    usage_columns = st.columns(5)
    usage_columns[0].metric("Consultas", dashboard["total_queries"])
    usage_columns[1].metric("Exitosas", dashboard["successful_queries"])
    usage_columns[2].metric("Con fallback", dashboard["fallback_queries"])
    usage_columns[3].metric("Duración promedio", f"{dashboard['average_duration_ms']:.2f} ms")
    usage_columns[4].metric("Favoritas", dashboard["favorite_queries"])
    chart_columns = st.columns(2)
    with chart_columns[0]:
        st.markdown("**Intenciones más usadas**")
        intents_frame = pd.DataFrame(dashboard["top_intents"])
        if intents_frame.empty:
            st.info("Sin actividad registrada.")
        else:
            st.bar_chart(intents_frame.set_index("intent"))
    with chart_columns[1]:
        st.markdown("**Consultas por día**")
        daily_frame = pd.DataFrame(dashboard["queries_by_day"])
        if daily_frame.empty:
            st.info("Sin actividad registrada.")
        else:
            st.line_chart(daily_frame.set_index("day"))
    st.markdown("**Proveedores usados y errores**")
    provider_column, error_column = st.columns(2)
    provider_column.dataframe(pd.DataFrame(dashboard["providers"]), hide_index=True, width="stretch")
    error_column.dataframe(pd.DataFrame(dashboard["errors"]), hide_index=True, width="stretch")


with dictionary_tab:
    st.subheader("Contrato de datos autorizado")
    for table, metadata in SCHEMA_CONTRACT.items():
        with st.expander(table):
            st.write(metadata["description"])
            st.dataframe(
                pd.DataFrame(metadata["columns"].items(), columns=["Campo", "Descripción"]),
                hide_index=True,
            )
    st.subheader("Métricas")
    st.dataframe(pd.DataFrame([
        {"Métrica": name, "Descripción": value.description, "Unidad": value.unit,
         "Mínimo": value.minimum_observations}
        for name, value in METRIC_CATALOG.items()
    ]), hide_index=True, width="stretch")
    with st.expander("Sinónimos"):
        st.json(SYNONYMS)


with diagnostic_tab:
    st.subheader("Estado de la aplicación")
    st.json(settings.safe_diagnostics())
    try:
        st.success("Conexión analítica disponible" if db.check_connectivity() else "Conexión no disponible")
        with st.expander("Esquema autorizado"):
            st.json(db.inspect_authorized_schema())
    except Exception as exc:
        st.error(f"Error de conexión: {exc}")
    st.info("Seguridad activa: AST, tablas y columnas autorizadas, límite de filas y acceso de solo lectura.")
    ollama_state = "configurado" if settings.ollama_model else "no configurado"
    st.write(f"Ollama: **{ollama_state}**")
    if st.button("Comprobar disponibilidad de Ollama", disabled=not bool(settings.ollama_model)):
        available, label = OllamaProvider(
            settings.ollama_base_url, settings.ollama_model, settings.ollama_timeout_seconds
        ).check_availability()
        (st.success if available else st.warning)(f"Ollama: {label}")
