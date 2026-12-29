"""Run bronze -> silver -> gold end to end.

Usage: python -m medallion.pipeline --input data/raw/events.jsonl --output data/lake
"""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from medallion import bronze, gold, silver
from medallion.generate import generate
from medallion.spark import get_spark

log = logging.getLogger("medallion")


class DataQualityError(RuntimeError):
    """Raised when the share of rejected rows is above the allowed threshold."""


def run(input_path: str, output_path: str, max_reject_rate: float = 0.10) -> dict:
    spark = get_spark()
    out = Path(output_path)

    raw = bronze.read_raw(spark, input_path)
    good, corrupt = bronze.split_corrupt(raw)
    good.write.mode("overwrite").parquet(str(out / "bronze/order_events"))
    corrupt.write.mode("overwrite").parquet(str(out / "quarantine/corrupt_records"))

    typed = silver.dedupe(silver.type_events(good))
    valid, rejected = silver.validate(typed)
    valid.write.mode("overwrite").parquet(str(out / "silver/order_events"))
    rejected.write.mode("overwrite").parquet(str(out / "quarantine/rejected_events"))
    orders = silver.latest_order_state(valid)
    orders.write.mode("overwrite").parquet(str(out / "silver/orders"))

    gold.daily_revenue_by_category(orders).write.mode("overwrite").partitionBy("category").parquet(
        str(out / "gold/daily_revenue_by_category")
    )
    gold.customer_summary(orders).write.mode("overwrite").parquet(str(out / "gold/customer_summary"))

    stats = {
        "raw_rows": raw.count(),
        "corrupt_rows": corrupt.count(),
        "duplicates_removed": good.count() - typed.count(),
        "rejected_rows": rejected.count(),
        "valid_events": valid.count(),
        "orders": orders.count(),
    }
    stats["reject_rate"] = round((stats["corrupt_rows"] + stats["rejected_rows"]) / max(stats["raw_rows"], 1), 4)
    (out / "_run_stats.json").write_text(json.dumps(stats, indent=2))
    log.info("run stats: %s", stats)
    if stats["reject_rate"] > max_reject_rate:
        raise DataQualityError(f"reject rate {stats['reject_rate']:.2%} exceeds {max_reject_rate:.0%}")
    return stats


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", default="data/raw/events.jsonl")
    p.add_argument("--output", default="data/lake")
    p.add_argument("--generate", action="store_true", help="create synthetic input first")
    p.add_argument("--max-reject-rate", type=float, default=0.10)
    a = p.parse_args()
    if a.generate:
        generate(Path(a.input))
    run(a.input, a.output, a.max_reject_rate)


if __name__ == "__main__":
    main()
