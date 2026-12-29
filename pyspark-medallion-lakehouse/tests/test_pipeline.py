import json

import pytest

from medallion.generate import generate
from medallion.pipeline import DataQualityError, run


def test_end_to_end(tmp_path):
    src = tmp_path / "events.jsonl"
    generate(src, n_orders=120, seed=3)
    stats = run(str(src), str(tmp_path / "lake"))
    assert stats["corrupt_rows"] >= 1
    assert stats["duplicates_removed"] >= 1
    assert stats["rejected_rows"] >= 1
    assert stats["orders"] <= 120
    assert (tmp_path / "lake/gold/daily_revenue_by_category").exists()
    assert json.loads((tmp_path / "lake/_run_stats.json").read_text()) == stats


def test_fails_when_reject_rate_too_high(tmp_path):
    src = tmp_path / "events.jsonl"
    generate(src, n_orders=120, seed=3)
    with pytest.raises(DataQualityError):
        run(str(src), str(tmp_path / "lake"), max_reject_rate=0.0)
