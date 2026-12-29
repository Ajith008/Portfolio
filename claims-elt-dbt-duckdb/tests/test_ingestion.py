import csv
from pathlib import Path

import duckdb
import pytest

from ingestion.generate_data import generate
from ingestion.load_raw import SchemaError, file_sha256, load


@pytest.fixture()
def raw_dir(tmp_path: Path) -> Path:
    generate(tmp_path / "raw", n_policies=200, seed=7)
    return tmp_path / "raw"


def test_generate_is_deterministic(tmp_path: Path) -> None:
    generate(tmp_path / "a", n_policies=50, seed=1)
    generate(tmp_path / "b", n_policies=50, seed=1)
    for name in ("policies", "claims", "payments"):
        assert file_sha256(tmp_path / "a" / f"{name}.csv") == file_sha256(tmp_path / "b" / f"{name}.csv")


def test_generate_injects_duplicates(raw_dir: Path) -> None:
    con = duckdb.connect()
    total, distinct = con.execute(
        "select count(*), count(distinct claim_id) from read_csv(?, all_varchar=true)",
        [str(raw_dir / "claims.csv")],
    ).fetchone()
    assert total > distinct, "generator should add duplicate claims for staging to remove"


def test_load_then_skip_unchanged(raw_dir: Path, tmp_path: Path) -> None:
    db = tmp_path / "wh.duckdb"
    assert set(load(raw_dir, db).values()) == {"loaded"}
    assert set(load(raw_dir, db).values()) == {"skipped"}


def test_reload_when_file_changes(raw_dir: Path, tmp_path: Path) -> None:
    db = tmp_path / "wh.duckdb"
    load(raw_dir, db)
    with (raw_dir / "policies.csv").open("a", newline="") as fh:
        csv.writer(fh).writerow(
            ["P999999", "AUTO", "VA", "1000.00", "2025-01-01", "2026-01-01", "2025-01-01 00:00:00"]
        )
    result = load(raw_dir, db)
    assert result["policies"] == "loaded"
    assert result["claims"] == "skipped"


def test_missing_column_raises(raw_dir: Path, tmp_path: Path) -> None:
    (raw_dir / "payments.csv").write_text("payment_id,claim_id\nX,Y\n")
    with pytest.raises(SchemaError):
        load(raw_dir, tmp_path / "wh.duckdb")


def test_missing_file_raises(raw_dir: Path, tmp_path: Path) -> None:
    (raw_dir / "claims.csv").unlink()
    with pytest.raises(FileNotFoundError):
        load(raw_dir, tmp_path / "wh.duckdb")
