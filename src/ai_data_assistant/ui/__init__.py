"""Componentes de interfaz; la entrada Streamlit vive en app.py."""
from .explorer import validate_explorer_selection
from .formatting import format_currency, format_percentage, format_result_frame

__all__ = ["validate_explorer_selection", "format_currency", "format_percentage", "format_result_frame"]
