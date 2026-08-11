SCHEMA_CONTRACT = {
    "price_observations": {
        "description": "Histórico ficticio de precios observados por producto y retailer.",
        "columns": {
            "id": "Identificador", "product": "Producto", "brand": "Marca/fabricante",
            "category": "Categoría", "model": "Modelo", "retailer": "Comercio/tienda/cadena",
            "price": "Precio observado", "currency": "Moneda ISO", "observed_at": "Fecha de relevamiento",
            "loaded_at": "Fecha de carga", "source": "Fuente", "external_product_id": "ID externo ficticio",
            "stock": "Disponibilidad", "image_url": "Imagen", "url": "URL ficticia",
        },
    },
    "pipeline_runs": {
        "description": "Ejecuciones ficticias del pipeline de ingesta.",
        "columns": {
            "id": "Identificador", "run_id": "ID de ejecución", "source": "Fuente", "status": "Estado",
            "started_at": "Inicio", "finished_at": "Fin", "records_received": "Recibidos",
            "records_inserted": "Insertados", "records_duplicated": "Duplicados",
            "records_rejected": "Rechazados", "error_type": "Tipo de error", "error_message": "Error",
        },
    },
    "data_quality_results": {
        "description": "Controles ficticios de calidad.",
        "columns": {"id": "Identificador", "run_id": "Ejecución", "check_name": "Control",
                    "severity": "Severidad", "affected_records": "Registros afectados",
                    "result": "Resultado", "executed_at": "Fecha de control"},
    },
}
ALLOWED_TABLES = frozenset(SCHEMA_CONTRACT)
ALLOWED_COLUMNS = frozenset(c for table in SCHEMA_CONTRACT.values() for c in table["columns"])
SYNONYMS = {"comercio": "retailer", "tienda": "retailer", "cadena": "retailer",
            "fabricante": "brand", "artículo": "product", "articulo": "product",
            "importe": "price", "valor": "price", "fecha de relevamiento": "observed_at",
            "ejecución": "pipeline_runs", "ejecucion": "pipeline_runs", "proceso": "pipeline_runs"}
METRICS = {"average_price": "AVG(price)", "minimum_price": "MIN(price)",
           "maximum_price": "MAX(price)", "observations": "COUNT(*)", "products": "COUNT(DISTINCT product)"}
