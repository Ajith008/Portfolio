"""The semantic layer: the only metrics, dimensions and tables tools may touch."""

TABLE = "mart.monthly_sales"

METRICS = {
    "revenue": ("sum(revenue)", "Total revenue in USD"),
    "units": ("sum(units)", "Units sold"),
    "gross_margin": ("sum(revenue) - sum(cost)", "Revenue minus cost, USD"),
    "gross_margin_pct": (
        "round(100.0 * (sum(revenue) - sum(cost)) / nullif(sum(revenue), 0), 2)",
        "Gross margin as % of revenue",
    ),
    "avg_selling_price": ("round(sum(revenue) / nullif(sum(units), 0), 2)", "Revenue per unit, USD"),
}

DIMENSIONS = {
    "region": "region",
    "category": "category",
    "channel": "channel",
    "month": "strftime(sales_month, '%Y-%m')",
    "year": "cast(year(sales_month) as varchar)",
}

MAX_ROWS = 500
