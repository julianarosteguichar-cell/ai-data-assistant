from __future__ import annotations

from ai_data_assistant.models import IntentName, RelatedQuery


RELATED_QUERY_CATALOG: dict[IntentName, tuple[RelatedQuery, ...]] = {
    "general_summary": (
        RelatedQuery(label="Comparar marcas", question="Precio promedio por marca", intent="brand_comparison"),
        RelatedQuery(label="Ver evolución", question="Evolución de precios", intent="price_evolution"),
        RelatedQuery(label="Revisar calidad", question="Calidad de datos", intent="data_quality"),
    ),
    "price_ranking": (
        RelatedQuery(label="Retailer más barato por modelo", question="Retailer más barato", intent="cheapest_retailer"),
        RelatedQuery(label="Medir dispersión", question="Dispersión de precios", intent="price_dispersion"),
        RelatedQuery(label="Comparar retailers", question="Comparación entre retailers", intent="retailer_comparison"),
    ),
    "average_price": (
        RelatedQuery(label="Comparar marcas", question="Precio promedio por marca", intent="brand_comparison"),
        RelatedQuery(label="Comparar categorías", question="Precio promedio por categoría", intent="category_comparison"),
        RelatedQuery(label="Ver evolución", question="Evolución de precios", intent="price_evolution"),
    ),
    "price_evolution": (
        RelatedQuery(label="Medir cambios", question="Variación de precios", intent="price_change"),
        RelatedQuery(label="Analizar volatilidad", question="Volatilidad de precios", intent="price_volatility"),
        RelatedQuery(label="Últimos tres meses", question="Evolución de precios últimos 3 meses", intent="price_evolution"),
    ),
    "retailer_comparison": (
        RelatedQuery(label="Retailer más barato", question="Retailer más barato", intent="cheapest_retailer"),
        RelatedQuery(label="Dispersión por modelo", question="Dispersión de precios", intent="price_dispersion"),
        RelatedQuery(label="Evolución temporal", question="Evolución de precios", intent="price_evolution"),
    ),
    "brand_comparison": (
        RelatedQuery(label="Comparar notebooks", question="Precio promedio por marca de notebooks", intent="brand_comparison"),
        RelatedQuery(label="Evolución temporal", question="Evolución de precios por marca", intent="price_evolution"),
        RelatedQuery(label="Medir volatilidad", question="Volatilidad de precios por marca", intent="price_volatility"),
        RelatedQuery(label="Comparar retailers", question="Comparación entre retailers", intent="retailer_comparison"),
    ),
    "category_comparison": (
        RelatedQuery(label="Cambio de precios", question="Variación de precios", intent="price_change"),
        RelatedQuery(label="Evolución temporal", question="Evolución de precios", intent="price_evolution"),
        RelatedQuery(label="Comparar marcas", question="Precio promedio por marca", intent="brand_comparison"),
    ),
    "pipeline_status": (
        RelatedQuery(label="Ver fallos", question="Fallos del pipeline", intent="pipeline_failures"),
        RelatedQuery(label="Revisar calidad", question="Calidad de datos", intent="data_quality"),
        RelatedQuery(label="Calidad del run fallido", question="Calidad de datos del run DEMO-RUN-005", intent="data_quality"),
    ),
    "price_change": (
        RelatedQuery(label="Mayores aumentos", question="Mayores aumentos de precio", intent="price_change"),
        RelatedQuery(label="Mayores caídas", question="Productos que bajaron de precio", intent="price_change"),
        RelatedQuery(label="Analizar volatilidad", question="Volatilidad de precios", intent="price_volatility"),
        RelatedQuery(label="Últimos tres meses", question="Variación de precios últimos 3 meses", intent="price_change"),
    ),
    "price_volatility": (
        RelatedQuery(label="Medir dispersión", question="Dispersión de precios", intent="price_dispersion"),
        RelatedQuery(label="Ver cambios", question="Variación de precios", intent="price_change"),
        RelatedQuery(label="Comparar retailers", question="Comparación entre retailers", intent="retailer_comparison"),
    ),
    "data_quality": (
        RelatedQuery(label="Errores por severidad", question="Calidad de datos por severidad", intent="data_quality"),
        RelatedQuery(label="Comparar ejecuciones", question="Estado de ejecuciones del pipeline", intent="pipeline_status"),
        RelatedQuery(label="Pipelines fallidos", question="Fallos del pipeline", intent="pipeline_failures"),
        RelatedQuery(label="Controles más afectados", question="Problemas de calidad más frecuentes", intent="data_quality"),
    ),
    "product_search": (
        RelatedQuery(label="Contar productos", question="Cantidad de productos por marca", intent="product_count"),
        RelatedQuery(label="Ver precios baratos", question="Productos más baratos", intent="price_ranking"),
        RelatedQuery(label="Comparar retailers", question="Comparación entre retailers", intent="retailer_comparison"),
    ),
    "product_count": (
        RelatedQuery(label="Contar por categoría", question="Cantidad de productos por categoría", intent="product_count"),
        RelatedQuery(label="Contar por retailer", question="Cantidad de productos por retailer", intent="product_count"),
        RelatedQuery(label="Resumen general", question="Resumen general", intent="general_summary"),
    ),
    "cheapest_retailer": (
        RelatedQuery(label="Comparar retailers", question="Comparación entre retailers", intent="retailer_comparison"),
        RelatedQuery(label="Medir dispersión", question="Dispersión de precios", intent="price_dispersion"),
        RelatedQuery(label="Buscar productos", question="Buscar notebooks", intent="product_search"),
    ),
    "price_dispersion": (
        RelatedQuery(label="Analizar volatilidad", question="Volatilidad de precios", intent="price_volatility"),
        RelatedQuery(label="Retailer más barato", question="Retailer más barato", intent="cheapest_retailer"),
        RelatedQuery(label="Ver cambios", question="Variación de precios", intent="price_change"),
    ),
    "pipeline_failures": (
        RelatedQuery(label="Estado general", question="Estado de ejecuciones del pipeline", intent="pipeline_status"),
        RelatedQuery(label="Revisar calidad", question="Calidad de datos", intent="data_quality"),
        RelatedQuery(label="Run fallido", question="Calidad de datos del run DEMO-RUN-005", intent="data_quality"),
    ),
}


HOME_SUGGESTIONS = {
    "Resumen": (
        RelatedQuery(label="Resumen general del negocio", question="Resumen general", intent="general_summary"),
        RelatedQuery(label="Cantidad de productos por marca", question="Cantidad de productos por marca", intent="product_count"),
    ),
    "Precios": (
        RelatedQuery(label="Productos más baratos", question="Productos más baratos", intent="price_ranking"),
        RelatedQuery(label="Productos más caros", question="Productos más caros", intent="price_ranking"),
        RelatedQuery(label="Productos con mayor volatilidad", question="Volatilidad de precios", intent="price_volatility"),
    ),
    "Comparaciones": (
        RelatedQuery(label="Marcas por precio promedio", question="Precio promedio por marca", intent="brand_comparison"),
        RelatedQuery(label="Retailer más barato por modelo", question="Retailer más barato", intent="cheapest_retailer"),
        RelatedQuery(label="Dispersión por modelo", question="Dispersión de precios", intent="price_dispersion"),
    ),
    "Evolución": (
        RelatedQuery(label="Evolución del precio promedio", question="Evolución de precios", intent="price_evolution"),
        RelatedQuery(label="Mayores cambios de precio", question="Variación de precios", intent="price_change"),
    ),
    "Calidad": (
        RelatedQuery(label="Problemas de calidad", question="Calidad de datos", intent="data_quality"),
        RelatedQuery(label="Calidad del último run fallido", question="Calidad de datos del run DEMO-RUN-005", intent="data_quality"),
    ),
    "Pipelines": (
        RelatedQuery(label="Estado de ejecuciones", question="Estado de ejecuciones del pipeline", intent="pipeline_status"),
        RelatedQuery(label="Ejecuciones fallidas o parciales", question="Fallos del pipeline", intent="pipeline_failures"),
    ),
}


def related_queries(intent: IntentName) -> list[RelatedQuery]:
    return list(RELATED_QUERY_CATALOG[intent])[:4]
