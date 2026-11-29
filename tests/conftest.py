import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from volve import data, states  # noqa: E402


@pytest.fixture(scope="session")
def daily():
    return data.load_daily()


@pytest.fixture(scope="session")
def monthly():
    return data.load_monthly()


@pytest.fixture(scope="session")
def days(daily):
    return states.classify(daily)
