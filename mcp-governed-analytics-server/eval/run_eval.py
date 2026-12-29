"""Check every tool answer against an independent pandas calculation.

This measures grounding: does the tool return exactly what the data says?
Usage: python eval/run_eval.py --db data/analytics.duckdb
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import duckdb
import pandas as pd

from governed_analytics.data import build
from governed_analytics.tools import Analytics


def expected(df: pd.DataFrame, check: dict) -> object:
    d = df.copy()
    for k, v in check.get("filter", {}).items():
        d = d[d["year"] == v] if k == "year" else d[d[k] == v]
    m = check["metric"]
    if check["kind"] == "scalar":
        if m == "gross_margin":
            return round(d["revenue"].sum() - d["cost"].sum(), 2)
        return round(d[m].sum(), 2)
    return d.groupby(check["dimension"])[m].sum().idxmax()


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--db", type=Path, default=Path("data/analytics.duckdb"))
    p.add_argument("--questions", type=Path, default=Path(__file__).with_name("questions.jsonl"))
    a = p.parse_args()
    if not a.db.exists():
        build(a.db)
    df = duckdb.connect(str(a.db), read_only=True).execute("select * from mart.monthly_sales").df()
    df["revenue"], df["cost"] = df["revenue"].astype(float), df["cost"].astype(float)
    df["year"] = pd.to_datetime(df["sales_month"]).dt.year
    tools = Analytics(a.db)

    passed, results = 0, []
    for line in a.questions.read_text().splitlines():
        q = json.loads(line)
        out = getattr(tools, q["tool"])(**q["args"])
        row = out["rows"][0]
        exp = expected(df, q["check"])
        got = row[q["check"]["metric"]] if q["check"]["kind"] == "scalar" else row[q["check"]["dimension"]]
        ok = abs(float(got) - float(exp)) < 0.01 if q["check"]["kind"] == "scalar" else got == exp
        passed += ok
        results.append(f"{'PASS' if ok else 'FAIL'}  {q['id']}  {q['question']}  -> {got} (expected {exp})")
    print("\n".join(results))
    print(f"\n{passed}/{len(results)} answers match the source data ({100 * passed / len(results):.1f}%)")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
