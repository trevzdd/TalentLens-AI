from datetime import date
from pathlib import Path

import pytest

from talentlens.vocab import Vocabulary

FIXTURES = Path(__file__).parent / "fixtures" / "cvs"
TODAY = date(2026, 12, 15)  # fixed "today", so experience counted up to "present" does not drift


@pytest.fixture(scope="session")
def vocab() -> Vocabulary:
    return Vocabulary()


@pytest.fixture
def fixture_bytes():
    return lambda name: (FIXTURES / name).read_bytes()
