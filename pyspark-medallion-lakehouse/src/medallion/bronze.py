"""Bronze: land raw JSON as-is with ingest metadata. Malformed lines are quarantined, never dropped."""

from __future__ import annotations

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql import types as T

RAW_SCHEMA = T.StructType(
    [
        T.StructField("event_id", T.StringType()),
        T.StructField("order_id", T.StringType()),
        T.StructField("customer_id", T.StringType()),
        T.StructField("category", T.StringType()),
        T.StructField("status", T.StringType()),
        T.StructField("unit_price", T.StringType()),
        T.StructField("quantity", T.StringType()),
        T.StructField("event_ts", T.StringType()),
        T.StructField("channel", T.StringType()),
        T.StructField("_corrupt_record", T.StringType()),
    ]
)


def read_raw(spark: SparkSession, path: str) -> DataFrame:
    return (
        spark.read.schema(RAW_SCHEMA)
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", "_corrupt_record")
        .json(path)
        .withColumn("_ingested_at", F.current_timestamp())
        .withColumn("_source_file", F.input_file_name())
        .cache()
    )


def split_corrupt(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    good = df.filter(F.col("_corrupt_record").isNull()).drop("_corrupt_record")
    bad = df.filter(F.col("_corrupt_record").isNotNull()).select("_corrupt_record", "_ingested_at", "_source_file")
    return good, bad
