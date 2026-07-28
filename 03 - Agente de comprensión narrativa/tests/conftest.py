"""Fixtures raíz compartidas por toda la suite."""
import pytest

from storage.fake_repo import FakeRepositorio
from storage.fake_vector_repo import FakeVectorRepositorio


@pytest.fixture
def repo() -> FakeRepositorio:
    return FakeRepositorio()


@pytest.fixture
def vector_repo() -> FakeVectorRepositorio:
    return FakeVectorRepositorio()
