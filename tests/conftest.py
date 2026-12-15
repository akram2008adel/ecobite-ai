from pathlib import Path

import pytest

from ecobite.data import load_sales
from ecobite.forecast import evaluate


@pytest.fixture(scope="session")
def sales():
    return load_sales(Path("data/synthetic_sales.csv").read_bytes())


@pytest.fixture(scope="session")
def study(sales):
    return evaluate(sales)
