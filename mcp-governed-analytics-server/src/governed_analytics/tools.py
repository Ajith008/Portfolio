"""Analytical tools. Every identifier comes from the catalog and every value is a bound parameter,
so an agent can never run free-form SQL. Each call is written to an audit log."""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

from governed_analytics.catalog import DIMENSIONS, MAX_ROWS, METRICS, TABLE

log = logging.getLogger(__name__)
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


class ToolInputError(ValueError):
    """Raised for any argument outside the catalog or in the wrong format."""


@dataclass
class Analytics:
    db_path: Path
    audit_path: Path | None = None
    _con: duckdb.DuckDBPyConnection | None = field(default=None, init=False, repr=False)

    @property
    def con(self) -> duckdb.DuckDBPyConnection:
        if self._con is None:
            self._con = duckdb.connect(str(self.db_path), read_only=True)
        return self._con

    # ---------- validation helpers ----------
    @staticmethod
    def _metric(name: str) -> str:
        if name not in METRICS:
            raise ToolInputError(f"unknown metric '{name}'. Choose from: {sorted(METRICS)}")
        return METRICS[name][0]

    @staticmethod
    def _dim(name: str) -> str:
        if name not in DIMENSIONS:
            raise ToolInputError(f"unknown dimension '{name}'. Choose from: {sorted(DIMENSIONS)}")
        return DIMENSIONS[name]

    @staticmethod
    def _month(value: str | None, label: str) -> str | None:
        if value is not None and not MONTH_RE.match(value):
            raise ToolInputError(f"{label} must look like YYYY-MM, got '{value}'")
        return value

    def _where(self, filters: dict[str, str] | None, start: str | None, end: str | None):
        clauses, params = [], []
        for dim, value in (filters or {}).items():
            if dim in ("month", "year"):
                raise ToolInputError("filter by time with start_month / end_month, not filters")
            clauses.append(f"{self._dim(dim)} = ?")
            params.append(str(value))
        if self._month(start, "start_month"):
            clauses.append("sales_month >= cast(? || '-01' as date)")
            params.append(start)
        if self._month(end, "end_month"):
            clauses.append("sales_month <= cast(? || '-01' as date)")
            params.append(end)
        return (" where " + " and ".join(clauses)) if clauses else "", params

    def _run(self, tool: str, args: dict, sql: str, params: list) -> dict[str, Any]:
        t0 = time.perf_counter()
        cur = self.con.execute(sql, params)
        cols = [d[0] for d in cur.description]
        rows = [dict(zip(cols, [float(v) if hasattr(v, "as_tuple") else v for v in r], strict=True))
                for r in cur.fetchall()]
        ms = round((time.perf_counter() - t0) * 1000, 1)
        result = {"rows": rows, "row_count": len(rows), "sql": sql, "params": params,
                  "source": TABLE, "elapsed_ms": ms}
        self._audit(tool, args, len(rows), ms)
        return result

    def _audit(self, tool: str, args: dict, rows: int, ms: float) -> None:
        if not self.audit_path:
            return
        self.audit_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": datetime.now(timezone.utc).isoformat(), "tool": tool, "args": args,
                 "row_count": rows, "elapsed_ms": ms}
        with self.audit_path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")

    # ---------- tools ----------
    def list_metrics(self) -> dict[str, Any]:
        """Describe every metric and dimension an agent is allowed to use."""
        return {
            "metrics": {k: v[1] for k, v in METRICS.items()},
            "dimensions": sorted(DIMENSIONS),
            "time_range": self.data_freshness(),
        }

    def data_freshness(self) -> dict[str, Any]:
        lo, hi, built = self.con.execute(
            f"select strftime(min(sales_month), '%Y-%m'), strftime(max(sales_month), '%Y-%m'), "
            f"(select max(built_at) from mart._meta) from {TABLE}"
        ).fetchone()
        return {"first_month": lo, "last_month": hi, "built_at": str(built)}

    def query_metric(self, metric: str, group_by: list[str] | None = None,
                     filters: dict[str, str] | None = None, start_month: str | None = None,
                     end_month: str | None = None, limit: int = 100) -> dict[str, Any]:
        """Aggregate one metric, optionally grouped and filtered."""
        expr = self._metric(metric)
        dims = [(d, self._dim(d)) for d in (group_by or [])]
        if not 1 <= int(limit) <= MAX_ROWS:
            raise ToolInputError(f"limit must be between 1 and {MAX_ROWS}")
        where, params = self._where(filters, start_month, end_month)
        select = ", ".join([f"{e} as {d}" for d, e in dims] + [f"{expr} as {metric}"])
        group = f" group by {', '.join(d for d, _ in dims)} order by {', '.join(d for d, _ in dims)}" if dims else ""
        sql = f"select {select} from {TABLE}{where}{group} limit {int(limit)}"
        args = {"metric": metric, "group_by": group_by, "filters": filters,
                "start_month": start_month, "end_month": end_month, "limit": limit}
        return self._run("query_metric", args, sql, params)

    def top_n(self, metric: str, dimension: str, n: int = 5, start_month: str | None = None,
              end_month: str | None = None) -> dict[str, Any]:
        """Rank the members of one dimension by a metric."""
        expr, dim = self._metric(metric), self._dim(dimension)
        if not 1 <= int(n) <= 50:
            raise ToolInputError("n must be between 1 and 50")
        where, params = self._where(None, start_month, end_month)
        sql = (f"select {dim} as {dimension}, {expr} as {metric} from {TABLE}{where} "
               f"group by 1 order by 2 desc limit {int(n)}")
        return self._run("top_n", {"metric": metric, "dimension": dimension, "n": n,
                                   "start_month": start_month, "end_month": end_month}, sql, params)

    def period_over_period(self, metric: str, dimension: str, period_a: str, period_b: str) -> dict[str, Any]:
        """Compare a metric between two months for each member of a dimension."""
        expr, dim = self._metric(metric), self._dim(dimension)
        self._month(period_a, "period_a")
        self._month(period_b, "period_b")
        sql = (
            f"with a as (select {dim} as k, {expr} as v from {TABLE} "
            f"where strftime(sales_month, '%Y-%m') = ? group by 1), "
            f"b as (select {dim} as k, {expr} as v from {TABLE} "
            f"where strftime(sales_month, '%Y-%m') = ? group by 1) "
            f"select coalesce(a.k, b.k) as {dimension}, a.v as period_a, b.v as period_b, "
            f"round(100.0 * (b.v - a.v) / nullif(a.v, 0), 2) as pct_change "
            f"from a full join b on a.k = b.k order by pct_change desc nulls last"
        )
        return self._run("period_over_period", {"metric": metric, "dimension": dimension,
                                                "period_a": period_a, "period_b": period_b},
                         sql, [period_a, period_b])
