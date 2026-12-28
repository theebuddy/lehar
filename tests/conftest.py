import os

os.environ["LEHAR_DB"] = ":memory:"   # tests must never touch your own decisions

import pytest

from lehar.demo import saved_model
from lehar.evaluate import Group


@pytest.fixture(scope="session")
def group():
    """1,500 fresh businesses, made once and only read."""
    return Group(1500, 4242)


@pytest.fixture(scope="session")
def policy():
    return saved_model()


@pytest.fixture
def desk():
    from app.desk import Desk
    return Desk(":memory:")
