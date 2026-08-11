from __future__ import annotations
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from sqlalchemy import create_engine, text

PRODUCTS = [
    ("Notebook Atlas 14", "Nova", "Notebooks", "N14", 820),
    ("Notebook Pro 15", "Orion", "Notebooks", "P15", 1190),
    ("TV Vision 50", "Nova", "Televisores", "V50", 610),
    ("TV Cinema 65", "Zenith", "Televisores", "C65", 990),
    ("Phone Air", "Orion", "Smartphones", "AIR", 540),
    ("Phone Max", "Zenith", "Smartphones", "MAX", 780),
]
RETAILERS = ["Mercado Central", "TecnoShop", "Digital House"]

DDL = [
"""CREATE TABLE price_observations (id INTEGER PRIMARY KEY, product TEXT NOT NULL, brand TEXT NOT NULL,
category TEXT NOT NULL, model TEXT NOT NULL, retailer TEXT NOT NULL, price REAL NOT NULL CHECK(price >= 0),
currency TEXT NOT NULL, observed_at TEXT NOT NULL, loaded_at TEXT NOT NULL, source TEXT NOT NULL,
external_product_id TEXT NOT NULL, stock INTEGER NOT NULL, image_url TEXT, url TEXT)""",
"""CREATE TABLE pipeline_runs (id INTEGER PRIMARY KEY, run_id TEXT UNIQUE NOT NULL, source TEXT NOT NULL,
status TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, records_received INTEGER NOT NULL,
records_inserted INTEGER NOT NULL, records_duplicated INTEGER NOT NULL, records_rejected INTEGER NOT NULL,
error_type TEXT, error_message TEXT)""",
"""CREATE TABLE data_quality_results (id INTEGER PRIMARY KEY, run_id TEXT NOT NULL, check_name TEXT NOT NULL,
severity TEXT NOT NULL, affected_records INTEGER NOT NULL, result TEXT NOT NULL, executed_at TEXT NOT NULL)""",
]

def _month_start(start: datetime, offset: int) -> datetime:
    month_index = start.year * 12 + (start.month - 1) + offset
    year, zero_based_month = divmod(month_index, 12)
    return start.replace(year=year, month=zero_based_month + 1, day=1)

def create_demo_database(path: Path | str, seed: int = 20260721, months: int = 9) -> Path:
    target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists(): target.unlink()
    engine = create_engine(f"sqlite:///{target.resolve()}")
    rng = random.Random(seed)
    start = datetime(2025, 11, 1, 10, tzinfo=timezone.utc)
    with engine.begin() as conn:
        for statement in DDL: conn.execute(text(statement))
        observation_id = 1
        for month in range(months):
            observed = _month_start(start, month)
            for product, brand, category, model, base in PRODUCTS:
                for r_index, retailer in enumerate(RETAILERS):
                    trend = 1 + month * (0.006 if category == "Notebooks" else -0.002)
                    price = round(base * trend * (0.96 + r_index * 0.035) * (1 + rng.uniform(-0.025, 0.025)), 2)
                    conn.execute(text("""INSERT INTO price_observations VALUES
                    (:id,:product,:brand,:category,:model,:retailer,:price,'USD',:observed,:loaded,'demo',:external,:stock,:image,:url)"""),
                    {"id": observation_id, "product": product, "brand": brand, "category": category,
                     "model": model, "retailer": retailer, "price": price, "observed": observed.date().isoformat(),
                     "loaded": (observed + timedelta(hours=1)).isoformat(), "external": f"DEMO-{observation_id:05d}",
                     "stock": 0 if observation_id % 17 == 0 else 1, "image": None,
                     "url": f"https://example.invalid/product/{observation_id}"})
                    observation_id += 1
        single_date = _month_start(start, months - 1) + timedelta(days=14)
        conn.execute(text("""INSERT INTO price_observations VALUES
        (:id,'Demo Single Sample','Nova','Notebooks','S1','TecnoShop',499.00,'USD',:observed,:loaded,
        'demo','DEMO-SINGLE-001',1,NULL,'https://example.invalid/product/single')"""),
        {"id": observation_id, "observed": single_date.date().isoformat(), "loaded": (single_date + timedelta(hours=1)).isoformat()})
        statuses = ["success", "success", "partial_success", "success", "failed", "success", "partial_success", "success", "success"]
        for i, status in enumerate(statuses):
            started = _month_start(start, i) + timedelta(hours=-2)
            received = 100 + i * 3; rejected = 0 if status == "success" else (4 if status == "partial_success" else received)
            conn.execute(text("""INSERT INTO pipeline_runs VALUES
            (:id,:run_id,'demo',:status,:started,:finished,:received,:inserted,:duplicated,:rejected,:error_type,:error_message)"""),
            {"id": i + 1, "run_id": f"DEMO-RUN-{i+1:03d}", "status": status, "started": started.isoformat(),
             "finished": (started + timedelta(minutes=8)).isoformat(), "received": received,
             "inserted": received - rejected - 2, "duplicated": 2, "rejected": rejected,
             "error_type": "DemoError" if status == "failed" else None,
             "error_message": "Falla ficticia controlada" if status == "failed" else None})
            conn.execute(text("INSERT INTO data_quality_results VALUES (:id,:run,:check,'warning',:affected,:result,:executed)"),
                         {"id": i + 1, "run": f"DEMO-RUN-{i+1:03d}", "check": "valid_price",
                          "affected": rejected, "result": "failed" if rejected else "passed",
                          "executed": (started + timedelta(minutes=7)).isoformat()})
    engine.dispose(); return target
