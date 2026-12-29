"""Load raw CSV files into DuckDB with SHA-256 change detection.

Each file's hash is stored in ``raw._load_manifest``. A file is reloaded only
when its content changes, so re-running the pipeline is idempotent and cheap.
"""

from __future__ import annotations

import argparse
import hashlib
import logging
import os
from pathlib import Path

import duckdb

log = logging.getLogger(__name__)

EXPECTED_COLUMNS = {
    "policies": {"policy_id", "line_of_business", "state", "annual_premium",
                 "effective_date", "expiration_date", "updated_at"},
    "claims": {"claim_id", "policy_id", "loss_date", "reported_date",
               "cause_of_loss", "status", "reserve_amount"},
    "payments": {"payment_id", "claim_id", "payment_date", "amount"},
}


class SchemaError(ValueError):
    """Raised when a source file does not have the expected columns."""


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_manifest(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists raw")
    con.execute(
        """
        create table if not exists raw._load_manifest (
            table_name varchar primary key,
            sha256 varchar not null,
            row_count bigint not null,
            loaded_at timestamp default current_timestamp
        )
        """
    )


def load(raw_dir: Path, db_path: Path) -> dict[str, str]:
    """Load every expected CSV. Returns {table: 'loaded' | 'skipped'}."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    results: dict[str, str] = {}
    with duckdb.connect(str(db_path)) as con:
        _ensure_manifest(con)
        for table, expected in EXPECTED_COLUMNS.items():
            path = raw_dir / f"{table}.csv"
            if not path.exists():
                raise FileNotFoundError(f"missing source file: {path}")

            digest = file_sha256(path)
            prev = con.execute(
                "select sha256 from raw._load_manifest where table_name = ?", [table]
            ).fetchone()
            if prev and prev[0] == digest:
                log.info("%s unchanged (sha256 %s...), skipping", table, digest[:12])
                results[table] = "skipped"
                continue

            header = set(con.execute(
                "select * from read_csv(?, all_varchar=true) limit 0", [str(path)]
            ).df().columns)
            missing = expected - header
            if missing:
                raise SchemaError(f"{path.name} is missing columns: {sorted(missing)}")

            # Land everything as VARCHAR; typing and cleaning happen in dbt staging.
            con.execute(
                f"create or replace table raw.{table} as "
                "select *, current_timestamp as _loaded_at, ? as _source_file "
                "from read_csv(?, all_varchar=true)",
                [path.name, str(path)],
            )
            rows = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
            con.execute(
                "insert or replace into raw._load_manifest (table_name, sha256, row_count) "
                "values (?, ?, ?)",
                [table, digest, rows],
            )
            log.info("loaded %s rows into raw.%s", rows, table)
            results[table] = "loaded"
    return results


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--db", type=Path, default=Path(os.getenv("DUCKDB_PATH", "data/warehouse.duckdb")))
    args = parser.parse_args()
    load(args.raw_dir, args.db)


if __name__ == "__main__":
    main()
