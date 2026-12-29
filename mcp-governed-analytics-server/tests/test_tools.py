import json

import pytest

from governed_analytics.tools import ToolInputError


def test_total_revenue_matches_raw_sum(tools):
    total = tools.query_metric("revenue")["rows"][0]["revenue"]
    raw = tools.con.execute("select sum(revenue) from mart.monthly_sales").fetchone()[0]
    assert total == pytest.approx(float(raw))


def test_group_by_and_filter(tools):
    out = tools.query_metric("units", group_by=["region"], filters={"channel": "online"})
    assert out["row_count"] == 5
    assert {r["region"] for r in out["rows"]} == {"Northeast", "Southeast", "Midwest", "Southwest", "West"}
    assert out["params"] == ["online"]


def test_top_n_is_sorted(tools):
    rows = tools.top_n("revenue", "category", n=3)["rows"]
    values = [r["revenue"] for r in rows]
    assert values == sorted(values, reverse=True) and len(rows) == 3


def test_period_over_period(tools):
    rows = tools.period_over_period("revenue", "region", "2024-01", "2024-02")["rows"]
    assert len(rows) == 5
    r = rows[0]
    assert r["pct_change"] == pytest.approx(round(100 * (r["period_b"] - r["period_a"]) / r["period_a"], 2))


@pytest.mark.parametrize("bad", [
    {"metric": "revenue; drop table mart.monthly_sales"},
    {"metric": "revenue", "group_by": ["region, cost"]},
    {"metric": "revenue", "filters": {"1=1 or region": "x"}},
    {"metric": "revenue", "start_month": "2024-01' or '1'='1"},
    {"metric": "revenue", "limit": 10_000},
])
def test_rejects_anything_outside_catalog(tools, bad):
    with pytest.raises(ToolInputError):
        tools.query_metric(**bad)


def test_filter_value_is_parameterised_not_injected(tools):
    out = tools.query_metric("revenue", filters={"region": "West' or '1'='1"})
    assert out["rows"][0]["revenue"] is None  # treated as a literal that matches nothing


def test_connection_is_read_only(tools):
    with pytest.raises(Exception, match="read-only"):
        tools.con.execute("delete from mart.monthly_sales")


def test_every_call_is_audited(tools):
    tools.list_metrics()
    tools.query_metric("revenue", group_by=["year"])
    tools.top_n("units", "channel", n=2)
    entries = [json.loads(x) for x in tools.audit_path.read_text().splitlines()]
    assert [e["tool"] for e in entries] == ["query_metric", "top_n"]
    assert entries[0]["args"]["group_by"] == ["year"]
