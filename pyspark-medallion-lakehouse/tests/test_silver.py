from datetime import datetime

from medallion import gold, silver

SCHEMA = (
    "event_id string, order_id string, customer_id string, category string, status string, "
    "unit_price string, quantity string, event_ts string, channel string, _ingested_at timestamp"
)


def _df(spark, rows):
    return spark.createDataFrame(rows, SCHEMA)


def test_dedupe_keeps_one_row_per_event(spark):
    t1, t2 = datetime(2026, 1, 1, 1), datetime(2026, 1, 1, 2)
    df = _df(spark, [
        ("E1", "O1", "C1", "home", "PAID", "10.00", "1", "2026-01-01T00:00:00", None, t1),
        ("E1", "O1", "C1", "home", "PAID", "10.00", "1", "2026-01-01T00:00:00", None, t2),
    ])
    assert silver.dedupe(silver.type_events(df)).count() == 1


def test_validate_quarantines_with_reasons(spark):
    t = datetime(2026, 1, 1)
    df = silver.type_events(_df(spark, [
        ("E1", "O1", "C1", "home", "PAID", "10.00", "2", "2026-01-01T00:00:00", "web", t),
        ("E2", "O2", "C1", "home", "PAID", "10.00", "-1", "2026-01-01T00:00:00", "web", t),
        ("E3", None, "C1", "home", "LOST", "10.00", "1", "not-a-date", "web", t),
    ]))
    valid, bad = silver.validate(df)
    assert [r.event_id for r in valid.collect()] == ["E1"]
    reasons = {r.event_id: set(r.failed_rules) for r in bad.collect()}
    assert reasons["E2"] == {"quantity_positive"}
    assert {"order_id_present", "status_known", "timestamp_parsed"} <= reasons["E3"]


def test_latest_state_handles_out_of_order_events(spark):
    t = datetime(2026, 1, 1)
    df = silver.type_events(_df(spark, [
        ("E2", "O1", "C1", "Home ", "shipped", "5.00", "2", "2026-01-03T00:00:00", None, t),
        ("E1", "O1", "C1", "home", "PAID", "5.00", "2", "2026-01-02T00:00:00", None, t),
    ]))
    row = silver.latest_order_state(df).collect()[0]
    assert row.status == "SHIPPED"
    assert row.category == "home"
    assert row.channel == "unknown"
    assert float(row.order_amount) == 10.0


def test_gold_excludes_cancelled_revenue(spark):
    t = datetime(2026, 1, 1)
    orders = silver.latest_order_state(silver.type_events(_df(spark, [
        ("E1", "O1", "C1", "toys", "DELIVERED", "20.00", "1", "2026-01-02T00:00:00", None, t),
        ("E2", "O2", "C1", "toys", "CANCELLED", "99.00", "1", "2026-01-02T00:00:00", None, t),
    ])))
    rev = gold.daily_revenue_by_category(orders).collect()
    assert len(rev) == 1 and float(rev[0].revenue) == 20.0
    cust = gold.customer_summary(orders).collect()[0]
    assert cust.order_count == 2 and cust.cancel_rate == 0.5
