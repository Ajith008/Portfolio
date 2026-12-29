# Governed Analytics MCP Server

A Model Context Protocol (MCP) server that lets an LLM agent answer business questions from a DuckDB data mart. The agent can only use approved metrics and dimensions. It never writes free-form SQL, every answer comes back with the exact query that produced it, and every call is logged.

> **Representative portfolio project.** An independent, clean-room build on synthetic sales data. It shares the idea, not the code or data, of the ClimateGPT MCP capstone I worked on at George Mason University. It is not connected to any employer's or client's systems.

## Business problem

Text-retrieval chatbots are unreliable for numeric questions. They paraphrase numbers, cannot aggregate, and are hard to audit. Teams that put LLMs in front of business data need three guarantees: answers come from the database, access stays inside an approved semantic layer, and every query can be traced.

## Architecture

```mermaid
flowchart LR
    U[User question] --> L[LLM agent / MCP client]
    L -->|tool call| S[MCP server<br/>server.py]
    S --> V[Validation<br/>catalog allowlist + YYYY-MM checks]
    V -->|rejects| E[ToolInputError<br/>with allowed values]
    V --> Q[Parameterised SQL builder]
    Q --> D[(DuckDB mart<br/>read-only connection)]
    D --> R[rows + SQL + params + source]
    R --> L
    S --> A[(audit.jsonl)]
```

## Tools

| Tool | Purpose |
| --- | --- |
| `list_metrics` | Approved metrics, dimensions and available month range |
| `query_metric` | Aggregate one metric with optional group-by, filters and month range |
| `top_n` | Rank members of a dimension by a metric |
| `period_over_period` | Compare a metric between two months for each member of a dimension |

## What it demonstrates

| Area | Where |
| --- | --- |
| Semantic layer as code: metrics and dimensions defined once | `catalog.py` |
| SQL-injection defence: identifiers from an allowlist, values as bound parameters | `tools.py`, `tests/test_tools.py` |
| Least privilege: read-only database connection | `Analytics.con` |
| Provenance in every answer (SQL, params, source table) and a JSONL audit trail | `_run`, `_audit` |
| Grounding evaluation: tool answers checked against an independent pandas calculation | `eval/run_eval.py` |
| MCP server built with the official Python SDK (v2 `MCPServer`) | `server.py` |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q                     # 15 tests
python eval/run_eval.py       # grounding check
python -m governed_analytics.server   # starts the MCP server on stdio
```

To use it from an MCP client such as Claude Desktop, add a server entry that runs `python -m governed_analytics.server` with `ANALYTICS_DB` set (see `.env.example`).

## Sample output

```
PASS  q01  What was total revenue in 2025?  -> 35137159.34 (expected 35137159.34)
PASS  q02  Which region had the highest revenue overall?  -> West (expected West)
...
8/8 answers match the source data (100.0%)
```

A `top_n` call returns rows plus provenance:

```json
{"rows": [{"category": "Accessories", "gross_margin_pct": 32.85}, "..."],
 "sql": "select category as category, round(...) as gross_margin_pct from mart.monthly_sales where sales_month >= cast(? || '-01' as date) ... limit 3",
 "params": ["2025-01", "2025-12"], "source": "mart.monthly_sales", "elapsed_ms": 31.0}
```

## Limitations and next steps

- The evaluation checks tool correctness, not an LLM's choice of tool. Next: an LLM-in-the-loop benchmark that scores tool selection and argument accuracy.
- Next: row-level security by caller identity, a Snowflake or Postgres backend, and a streamable-HTTP transport behind authentication.

## Authorship

Written and maintained by Ajith Raju, with AI-assisted development. Every file has been reviewed, and the pipeline runs and passes its tests locally and in CI.
