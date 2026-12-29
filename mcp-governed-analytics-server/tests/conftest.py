import pytest

from governed_analytics.data import build
from governed_analytics.tools import Analytics


@pytest.fixture(scope="session")
def db(tmp_path_factory):
    return build(tmp_path_factory.mktemp("wh") / "analytics.duckdb", months=12)


@pytest.fixture()
def tools(db, tmp_path):
    return Analytics(db, audit_path=tmp_path / "audit.jsonl")
