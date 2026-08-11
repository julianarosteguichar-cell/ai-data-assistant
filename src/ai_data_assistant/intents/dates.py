from __future__ import annotations
import calendar
import re
from datetime import date, timedelta
from ai_data_assistant.models import DateRange

def _month_shift(value: date, months: int) -> date:
    index = value.year * 12 + value.month - 1 + months
    year, month = divmod(index, 12)
    day = min(value.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day)

def _quarter_start(value: date) -> date:
    return date(value.year, ((value.month - 1) // 3) * 3 + 1, 1)

def extract_date_range(question: str, today: date | None = None) -> DateRange:
    from .engine import normalize
    q, today = normalize(question), today or date.today()
    explicit = re.search(r"entre\s+(\d{4}-\d{2}-\d{2})\s+y\s+(\d{4}-\d{2}-\d{2})", q)
    if explicit:
        start, end = date.fromisoformat(explicit.group(1)), date.fromisoformat(explicit.group(2))
        if start > end: raise ValueError("La fecha inicial no puede ser posterior a la final")
        return DateRange(start=start, end=end, label=f"{start} a {end}")
    closed = re.search(r"desde\s+(\d{4}-\d{2}-\d{2})\s+hasta\s+(\d{4}-\d{2}-\d{2})", q)
    if closed:
        start, end = date.fromisoformat(closed.group(1)), date.fromisoformat(closed.group(2))
        if start > end: raise ValueError("La fecha inicial no puede ser posterior a la final")
        return DateRange(start=start, end=end, label=f"{start} a {end}")
    since = re.search(r"desde\s+(\d{4}-\d{2}-\d{2})", q)
    until = re.search(r"hasta\s+(\d{4}-\d{2}-\d{2})", q)
    if since: return DateRange(start=date.fromisoformat(since.group(1)), end=today, label=f"desde {since.group(1)}")
    if until: return DateRange(end=date.fromisoformat(until.group(1)), label=f"hasta {until.group(1)}")
    if "hoy" in q: return DateRange(start=today, end=today, label="hoy")
    if "ayer" in q:
        value = today - timedelta(days=1); return DateRange(start=value, end=value, label="ayer")
    if "semana pasada" in q:
        start = today - timedelta(days=today.weekday() + 7); return DateRange(start=start, end=start + timedelta(days=6), label="semana pasada")
    if "esta semana" in q:
        return DateRange(start=today - timedelta(days=today.weekday()), end=today, label="esta semana")
    if "trimestre pasado" in q:
        end = _quarter_start(today) - timedelta(days=1); start = _quarter_start(end)
        return DateRange(start=start, end=end, label="trimestre pasado")
    if "este trimestre" in q:
        return DateRange(start=_quarter_start(today), end=today, label="este trimestre")
    if "mes pasado" in q:
        end = today.replace(day=1) - timedelta(days=1)
        return DateRange(start=end.replace(day=1), end=end, label="mes pasado")
    if "este mes" in q: return DateRange(start=today.replace(day=1), end=today, label="este mes")
    if "ano pasado" in q:
        return DateRange(start=date(today.year - 1, 1, 1), end=date(today.year - 1, 12, 31), label="año pasado")
    if "este ano" in q: return DateRange(start=date(today.year, 1, 1), end=today, label="este año")
    match = re.search(r"ultimos?\s+(\d+)\s+(dias?|semanas?|meses?|trimestres?)", q)
    if match:
        amount, unit = int(match.group(1)), match.group(2)
        if not 1 <= amount <= 120: raise ValueError("El rango temporal solicitado está fuera de límites")
        if unit.startswith("dia"): start = today - timedelta(days=amount)
        elif unit.startswith("semana"): start = today - timedelta(weeks=amount)
        elif unit.startswith("mes"): start = _month_shift(today, -amount)
        else: start = _month_shift(today, -3 * amount)
        return DateRange(start=start, end=today, label=f"últimos {amount} {unit}")
    if "ultimo trimestre" in q or "ultimos tres meses" in q:
        return DateRange(start=today - timedelta(days=90), end=today, label="últimos tres meses")
    if "ultimos seis meses" in q:
        return DateRange(start=today - timedelta(days=180), end=today, label="últimos seis meses")
    return DateRange()
