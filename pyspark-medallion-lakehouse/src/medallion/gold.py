"""Gold: business-ready aggregates."""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def daily_revenue_by_category(orders: DataFrame) -> DataFrame:
    """Revenue counts only orders that were not cancelled."""
    return (
        orders.filter(F.col("status") != "CANCELLED")
        .groupBy(F.to_date("event_ts").alias("order_date"), "category")
        .agg(
            F.countDistinct("order_id").alias("orders"),
            F.sum("order_amount").cast("decimal(14,2)").alias("revenue"),
        )
    )


def customer_summary(orders: DataFrame) -> DataFrame:
    return orders.groupBy("customer_id").agg(
        F.countDistinct("order_id").alias("order_count"),
        F.sum(F.when(F.col("status") != "CANCELLED", F.col("order_amount")).otherwise(0))
        .cast("decimal(14,2)")
        .alias("lifetime_value"),
        F.avg(F.when(F.col("status") == "CANCELLED", 1).otherwise(0)).alias("cancel_rate"),
        F.max("event_ts").alias("last_activity_ts"),
    )
