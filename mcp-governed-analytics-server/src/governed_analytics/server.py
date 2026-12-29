"""MCP server exposing the governed analytics tools over stdio.

Run:  python -m governed_analytics.server
Configure the database with ANALYTICS_DB (default: data/analytics.duckdb).
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from governed_analytics.data import build
from governed_analytics.tools import Analytics


def create_server(db_path: Path, audit_path: Path | None = None) -> MCPServer:
    if not db_path.exists():
        build(db_path)
    analytics = Analytics(db_path, audit_path)
    server = MCPServer(
        "governed-analytics",
        instructions=(
            "Answer questions about sales only by calling these tools. Call list_metrics first. "
            "Quote numbers exactly as returned and cite the tool used."
        ),
    )

    @server.tool()
    def list_metrics() -> dict[str, Any]:
        """List allowed metrics, dimensions and the available month range."""
        return analytics.list_metrics()

    @server.tool()
    def query_metric(metric: str, group_by: list[str] | None = None, filters: dict[str, str] | None = None,
                     start_month: str | None = None, end_month: str | None = None,
                     limit: int = 100) -> dict[str, Any]:
        """Aggregate a metric. group_by/filters use dimension names; months are YYYY-MM."""
        return analytics.query_metric(metric, group_by, filters, start_month, end_month, limit)

    @server.tool()
    def top_n(metric: str, dimension: str, n: int = 5, start_month: str | None = None,
              end_month: str | None = None) -> dict[str, Any]:
        """Rank members of a dimension by a metric."""
        return analytics.top_n(metric, dimension, n, start_month, end_month)

    @server.tool()
    def period_over_period(metric: str, dimension: str, period_a: str, period_b: str) -> dict[str, Any]:
        """Compare a metric between two months (YYYY-MM) for each member of a dimension."""
        return analytics.period_over_period(metric, dimension, period_a, period_b)

    return server


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    db = Path(os.getenv("ANALYTICS_DB", "data/analytics.duckdb"))
    audit = Path(os.getenv("ANALYTICS_AUDIT_LOG", "data/audit.jsonl"))
    create_server(db, audit).run("stdio")


if __name__ == "__main__":
    main()
