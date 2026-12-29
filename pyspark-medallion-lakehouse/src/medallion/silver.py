"""Silver: typed, de-duplicated, validated events and the latest state per order."""

from __future__ import annotations

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

VALID_STATUSES = ["CREATED", "PAID", "SHIPPED", "DELIVERED", "CANCELLED"]


def rules() -> dict:
    """Rule name -> condition a VALID row satisfies. Built lazily (needs an active Spark session)."""
    return {
        "order_id_present": F.col("order_id").isNotNull(),
        "quantity_positive": F.col("quantity") > 0,
        "price_non_negative": F.col("unit_price") >= 0,
        "status_known": F.col("status").isin(VALID_STATUSES),
        "timestamp_parsed": F.col("event_ts").isNotNull(),
    }


def type_events(df: DataFrame) -> DataFrame:
    return df.select(
        "event_id",
        "order_id",
        "customer_id",
        F.lower(F.trim("category")).alias("category"),
        F.upper(F.trim("status")).alias("status"),
        F.col("unit_price").cast("decimal(10,2)").alias("unit_price"),
        F.col("quantity").cast("int").alias("quantity"),
        F.to_timestamp("event_ts").alias("event_ts"),
        F.coalesce(F.col("channel"), F.lit("unknown")).alias("channel"),
        "_ingested_at",
    )


def dedupe(df: DataFrame) -> DataFrame:
    """Keep one row per event_id (the most recently ingested copy)."""
    w = Window.partitionBy("event_id").orderBy(F.col("_ingested_at").desc())
    return df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn")


def validate(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Split rows into valid and quarantined. Quarantined rows carry the failed rule names."""
    failed = F.array_compact(
        F.array(*[F.when(~F.coalesce(cond, F.lit(False)), F.lit(name)) for name, cond in rules().items()])
    )
    tagged = df.withColumn("failed_rules", failed)
    valid = tagged.filter(F.size("failed_rules") == 0).drop("failed_rules")
    quarantined = tagged.filter(F.size("failed_rules") > 0)
    return valid, quarantined


def latest_order_state(events: DataFrame) -> DataFrame:
    """Latest status per order, robust to events arriving out of order."""
    w = Window.partitionBy("order_id").orderBy(F.col("event_ts").desc(), F.col("event_id").desc())
    return (
        events.withColumn("_rn", F.row_number().over(w))
        .filter("_rn = 1")
        .drop("_rn")
        .withColumn("order_amount", F.col("unit_price") * F.col("quantity"))
    )
