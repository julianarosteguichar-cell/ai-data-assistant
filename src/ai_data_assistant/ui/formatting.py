from __future__ import annotations

import pandas as pd


def format_currency(value, currency="USD") -> str:
    if value is None:
        return "—"
    return f"{currency} {float(value):,.2f}"


def format_percentage(value) -> str:
    if value is None:
        return "—"
    return f"{float(value):,.2f}%"


def format_result_frame(rows: list[dict]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    percentage_columns = {
        column for column in frame.columns
        if "percentage" in column or "rate" in column or column == "coefficient_variation"
    }
    currency_columns = {
        "price", "average_price", "minimum_price", "maximum_price", "median_price",
        "first_price", "last_price", "absolute_change", "price_range", "standard_deviation",
    } & set(frame.columns)
    formatted = frame.copy()
    for column in percentage_columns:
        formatted[column] = formatted[column].map(format_percentage)
    for column in currency_columns:
        formatted[column] = [
            format_currency(value, row_currency if pd.notna(row_currency) else "USD")
            for value, row_currency in zip(
                frame[column], frame.get("currency", pd.Series(["USD"] * len(frame)))
            )
        ]
    return formatted
