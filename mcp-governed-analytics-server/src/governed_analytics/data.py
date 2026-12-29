"""Build a small synthetic sales warehouse in DuckDB. All values are random."""

from __future__ import annotations

import random
from datetime import date
from pathlib import Path

import duckdb

REGIONS = ["Northeast", "Southeast", "Midwest", "Southwest", "West"]
CATEGORIES = {"Laptops": 900, "Monitors": 250, "Accessories": 40, "Software": 120, "Services": 300}
CHANNELS = ["online", "retail", "partner"]


def _months(start: date, n: int) -> list[date]:
    out, y, m = [], start.year, start.month
    for _ in range(n):
        out.append(date(y, m, 1))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def build(db_path: Path, seed: int = 7, months: int = 24) -> Path:
    rng = random.Random(seed)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for month in _months(date(2024, 1, 1), months):
        for region in REGIONS:
            for category, price in CATEGORIES.items():
                for channel in CHANNELS:
                    units = max(0, int(rng.gauss(120, 35)))
                    unit_price = round(price * rng.uniform(0.85, 1.15), 2)
                    revenue = round(units * unit_price, 2)
                    cost = round(revenue * rng.uniform(0.55, 0.8), 2)
                    rows.append((month, region, category, channel, units, revenue, cost))
    with duckdb.connect(str(db_path)) as con:
        con.execute("create schema if not exists mart")
        con.execute(
            """
            create or replace table mart.monthly_sales (
                sales_month date not null,
                region varchar not null,
                category varchar not null,
                channel varchar not null,
                units integer not null,
                revenue decimal(14, 2) not null,
                cost decimal(14, 2) not null
            )
            """
        )
        con.executemany("insert into mart.monthly_sales values (?, ?, ?, ?, ?, ?, ?)", rows)
        con.execute(
            "create or replace table mart._meta as select current_timestamp as built_at, ? as seed",
            [seed],
        )
    return db_path
