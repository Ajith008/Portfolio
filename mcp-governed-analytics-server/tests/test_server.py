import asyncio

from governed_analytics.server import create_server


def test_server_registers_tools(db):
    server = create_server(db)
    names = {t.name for t in asyncio.run(server.list_tools())}
    assert names == {"list_metrics", "query_metric", "top_n", "period_over_period"}


def test_server_tool_call_returns_grounded_rows(db):
    server = create_server(db)
    result = asyncio.run(server.call_tool("top_n", {"metric": "revenue", "dimension": "region", "n": 2}))
    text = str(result)
    assert "region" in text and "revenue" in text
