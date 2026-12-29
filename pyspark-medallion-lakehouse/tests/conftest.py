import pytest

from medallion.spark import get_spark


@pytest.fixture(scope="session")
def spark():
    s = get_spark("tests", master="local[1]")
    s.sparkContext.setLogLevel("ERROR")
    yield s
    s.stop()
